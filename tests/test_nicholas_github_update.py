import ast
import base64
import hashlib
import json
import os
from pathlib import Path
from enum import IntEnum, IntFlag
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
from types import SimpleNamespace
import unittest
from unittest.mock import patch


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
NAMES = {"fetch_nicholas_update_via_npcore", "validate_nicholas_source", "stage_nicholas_update"}
NODES = [node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name in NAMES]
HELPER_NODE = next(
    node for node in TREE.body if isinstance(node, ast.Assign)
    and any(isinstance(t, ast.Name) and t.id == "NICHOLAS_UPDATE_HELPER" for t in node.targets)
)
HELPER = ast.literal_eval(HELPER_NODE.value)
MODULE = compile(ast.Module(body=NODES, type_ignores=[]), "<nicholas-update>", "exec")
ns = {
    "shutil": shutil, "subprocess": subprocess, "os": os, "Path": Path, "IS_WIN": False,
    "CREATE_NO_WINDOW": 0x08000000, "base64": base64, "hashlib": hashlib,
    "json": json,
}
exec(MODULE, ns)


def example_source():
    return ('APP_NAME = "Nicholas"\nclass NicholasApp(QObject):\n    pass\n'
            'if __name__ == "__main__":\n    pass\n' + "# filler\n" * 14000).encode()


class FakeMessageBox:
    class StandardButton(IntFlag):
        Yes = 0x4000
        No = 0x10000

    class Icon(IntEnum):
        Question = 4

    instances = []
    response = StandardButton.No

    def __init__(self, parent):
        self.parent = parent
        self.labels = {}
        self.icon = None
        self.title = None
        self.text = None
        self.buttons = None
        self.default = None
        self.escape = None
        self.instances.append(self)

    def setIcon(self, value):
        self.icon = value

    def setWindowTitle(self, value):
        self.title = value

    def setText(self, value):
        self.text = value

    def setStandardButtons(self, value):
        self.buttons = value

    def setDefaultButton(self, value):
        self.default = value

    def setEscapeButton(self, value):
        self.escape = value

    def button(self, choice):
        return SimpleNamespace(setText=lambda label: self.labels.__setitem__(choice, label))

    def exec(self):
        return self.response


class NicholasUpdaterTests(unittest.TestCase):
    def test_update_confirmation_has_russian_buttons_and_safe_default(self):
        methods = [next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
                        and n.name == name)
                   for name in ("russian_question", "ask_russian_confirmation")]
        namespace = {"QMessageBox": FakeMessageBox}
        exec(compile(ast.Module(body=methods, type_ignores=[]),
                     "<russian-confirmation>", "exec"), namespace)
        FakeMessageBox.instances.clear()
        FakeMessageBox.response = FakeMessageBox.StandardButton.No
        confirmation = namespace["ask_russian_confirmation"]
        self.assertFalse(confirmation(None, "Обновление Николаса", "Проверить обновление?"))
        box = FakeMessageBox.instances[-1]
        self.assertEqual(box.title, "Обновление Николаса")
        self.assertEqual(box.text, "Проверить обновление?")
        self.assertEqual(box.icon, FakeMessageBox.Icon.Question)
        self.assertEqual(box.buttons, FakeMessageBox.StandardButton.Yes | FakeMessageBox.StandardButton.No)
        self.assertEqual(box.labels, {
            FakeMessageBox.StandardButton.Yes: "Да",
            FakeMessageBox.StandardButton.No: "Нет",
        })
        self.assertEqual(box.default, FakeMessageBox.StandardButton.No)
        self.assertEqual(box.escape, FakeMessageBox.StandardButton.No)
        FakeMessageBox.response = FakeMessageBox.StandardButton.Yes
        self.assertTrue(confirmation(None, "Обновление Николаса", "Подтверди?"))

    def test_updater_uses_localized_confirmation_instead_of_native_question(self):
        app = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
        update = next(n for n in app.body if isinstance(n, ast.FunctionDef)
                      and n.name == "_github_update_finished")
        source = ast.unparse(update)
        self.assertIn("ask_russian_confirmation(", source)
        self.assertNotIn("QMessageBox.question(", source)
        self.assertIn("stage_nicholas_update(", source)

    def test_updater_skips_replacement_when_local_and_release_match(self):
        app = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                   and n.name == "NicholasApp")
        method = next(n for n in app.body if isinstance(n, ast.FunctionDef)
                      and n.name == "_github_update_finished")
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "Nicholas.py"
            content = b"already current"
            script.write_bytes(content)
            information = []
            confirmations = []
            namespace = {
                "SCRIPT_PATH": script,
                "hashlib": hashlib,
                "russian_information": lambda *args: information.append(args),
                "ask_russian_confirmation": lambda *args: confirmations.append(args),
            }
            exec(compile(ast.Module(body=[method], type_ignores=[]),
                         "<update-finished>", "exec"), namespace)
            owner = SimpleNamespace(
                _github_update_busy=True,
                _nicholas_update_source="NPCore → GitHub (main)",
            )
            namespace["_github_update_finished"](owner, content, "")
            self.assertFalse(owner._github_update_busy)
            self.assertFalse(confirmations)
            self.assertEqual(len(information), 1)
            self.assertIn("Файлы совпадают", information[0][2])
            self.assertIn("NPCore", information[0][2])

    def test_updater_displays_source_and_both_hashes_before_replacement(self):
        app = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                   and n.name == "NicholasApp")
        method = next(n for n in app.body if isinstance(n, ast.FunctionDef)
                      and n.name == "_github_update_finished")
        with tempfile.TemporaryDirectory() as temp:
            script = Path(temp) / "Nicholas.py"
            script.write_bytes(b"installed file")
            received = b"different file"
            confirmations = []
            namespace = {
                "SCRIPT_PATH": script,
                "hashlib": hashlib,
                "ask_russian_confirmation": lambda *args: confirmations.append(args) or False,
            }
            exec(compile(ast.Module(body=[method], type_ignores=[]),
                         "<update-finished>", "exec"), namespace)
            owner = SimpleNamespace(
                _github_update_busy=True,
                _nicholas_update_source="NPCore → GitHub (main)",
            )
            namespace["_github_update_finished"](owner, received, "")
            self.assertEqual(len(confirmations), 1)
            message = confirmations[0][2]
            self.assertIn("NPCore → GitHub", message)
            self.assertIn(hashlib.sha256(b"installed file").hexdigest()[:12], message)
            self.assertIn(hashlib.sha256(received).hexdigest()[:12], message)
            self.assertEqual(script.read_bytes(), b"installed file")

    def test_ready_token_is_randomized_and_bounded_to_script_directory(self):
        names = ("update_ready_token", "acknowledge_nicholas_update")
        funcs = [next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == name)
                 for name in names]
        class FakeServer:
            def isListening(self):
                return True
        namespace = {"re": __import__("re"), "SCRIPT_PATH": None,
                     "os": os, "log": SimpleNamespace(exception=lambda _: None)}
        exec(compile(ast.fix_missing_locations(ast.Module(body=funcs, type_ignores=[])),
                     "<update-ready>", "exec"), namespace)
        with tempfile.TemporaryDirectory() as temp:
            namespace["SCRIPT_PATH"] = Path(temp) / "Nicholas.py"
            token = "c" * 32
            self.assertEqual(namespace["update_ready_token"](
                ["--launcher=1:2", "--nicholas-update-ready=" + token]), token)
            self.assertIsNone(namespace["update_ready_token"](["--nicholas-update-ready=../evil"]))
            self.assertIsNone(namespace["update_ready_token"]([
                "--nicholas-update-ready=" + token,
                "--nicholas-update-ready=" + token]))
            app = SimpleNamespace(_quitting=False)
            namespace["acknowledge_nicholas_update"](token, FakeServer(), app)
            self.assertEqual((Path(temp) / (".Nicholas-update-ready-" + token))
                             .read_text(encoding="ascii"), token)
            namespace["acknowledge_nicholas_update"]("../evil", FakeServer(), app)
            self.assertFalse((Path(temp) / "evil").exists())
            namespace["acknowledge_nicholas_update"]("d" * 32, FakeServer(),
                                                    SimpleNamespace(_quitting=True))
            self.assertFalse((Path(temp) / (".Nicholas-update-ready-" + "d"*32)).exists())

    def test_main_only_acknowledges_after_qt_event_loop_is_scheduled(self):
        source = ast.unparse(next(n for n in TREE.body
                                  if isinstance(n, ast.FunctionDef) and n.name == "main"))
        self.assertIn("update_ready_token(sys.argv[1:])", source)
        self.assertIn("QTimer.singleShot(1200", source)
        self.assertIn("acknowledge_nicholas_update", source)
        self.assertLess(source.index("nick = NicholasApp("),
                        source.index("QTimer.singleShot(1200"))
        self.assertIn("ready_token is None and relaunch_under_own_exe", source)

    def test_menu_has_github_update_command(self):
        app = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "NicholasApp")
        menu = next(node for node in app.body if isinstance(node, ast.FunctionDef) and node.name == "build_menu")
        method_names = {node.name for node in app.body if isinstance(node, ast.FunctionDef)}
        self.assertIn("Обновить с GitHub", ast.unparse(menu))
        self.assertNotIn("gh auth", ast.unparse(menu))
        for method in ("update_from_github", "_github_update_worker", "_github_update_finished"):
            self.assertIn(method, method_names)

    def test_validate_source_accepts_valid_and_rejects_invalid_syntax(self):
        ns["validate_nicholas_source"](example_source())
        with self.assertRaises(SyntaxError):
            ns["validate_nicholas_source"](example_source() + b"\nif =\n")
        with self.assertRaisesRegex(ValueError, "не похож"):
            ns["validate_nicholas_source"](b"print(123)\n" * 16000)

    def test_download_uses_npcore_pairing_without_github_cli(self):
        blob = example_source()
        sha = hashlib.sha1(b"blob " + str(len(blob)).encode() + b"\0" + blob).hexdigest()
        data = {"ok": True, "encoding": "base64",
                "content": base64.b64encode(blob).decode(), "sha": sha}
        ns["load_link"] = lambda: ("https://example.org", "paired-token")
        ns["http_json"] = lambda method, url, token="", timeout=0: (
            data if (method, url, token) == (
                "GET", "https://example.org/api/desk/nicholas/update", "paired-token"
            ) else None
        )
        ns["urllib"] = __import__("urllib")
        self.assertEqual(ns["fetch_nicholas_update_via_npcore"](), blob)
        data["sha"] = "bad"
        with self.assertRaisesRegex(RuntimeError, "некорректный"):
            ns["fetch_nicholas_update_via_npcore"]()

    def test_download_requires_npcore_pairing(self):
        ns["load_link"] = lambda: None
        ns["urllib"] = __import__("urllib")
        with self.assertRaisesRegex(RuntimeError, "Подключи Николаса"):
            ns["fetch_nicholas_update_via_npcore"]()

    def test_stage_is_atomic_and_does_not_replace_original(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "Nicholas.py"
            target.write_text("original", encoding="utf-8")
            pending = ns["stage_nicholas_update"](target, b"updated")
            self.assertEqual(target.read_text(encoding="utf-8"), "original")
            self.assertEqual(pending.read_bytes(), b"updated")

    @unittest.skipIf(sys.platform == "win32", "Helper test uses a Linux background process")
    def test_helper_cleans_pending_when_sha_is_wrong(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "Nicholas.py"
            target.write_text("original", encoding="utf-8")
            pending = Path(temp) / ".Nicholas-update-test.tmp"
            pending.write_text("partial", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-c", HELPER, "99999999", str(target),
                 str(pending), "0" * 64, sys.executable, "0"],
                timeout=12, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(pending.exists())
            self.assertEqual(target.read_text(encoding="utf-8"), "original")
            self.assertFalse(list(Path(temp).glob("Nicholas.py.backup-*")))

    @unittest.skipIf(sys.platform == "win32", "Helper test uses a Linux background process")
    def test_helper_preserves_existing_backup_on_collision(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "Nicholas.py"
            target.write_text("current-version", encoding="utf-8")
            pending = Path(temp) / ".Nicholas-update-staged.tmp"
            pending.write_text("new-version", encoding="utf-8")
            backup = target.with_name(
                target.name + ".backup-" + time.strftime("%Y%m%d-%H%M%S"))
            backup.write_text("stale-backup", encoding="utf-8")
            digest = hashlib.sha256(pending.read_bytes()).hexdigest()
            result = subprocess.run(
                [sys.executable, "-c", HELPER, "99999999", str(target),
                 str(pending), digest, sys.executable, "0"],
                timeout=12, capture_output=True)
            self.assertEqual(result.returncode, 1)
            self.assertFalse(pending.exists())
            self.assertEqual(target.read_text(encoding="utf-8"), "current-version")
            self.assertEqual(backup.read_text(encoding="utf-8"), "stale-backup")

    @unittest.skipIf(sys.platform == "win32", "Helper test uses a Linux background process")
    def test_new_version_crash_rolls_back_and_keeps_backup(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "Nicholas.py"
            target.write_text("old = 'working'\n", encoding="utf-8")
            pending = Path(temp) / "pending"
            pending.write_text("raise RuntimeError('broken startup')\n", encoding="utf-8")
            digest = hashlib.sha256(pending.read_bytes()).hexdigest()
            env = {**os.environ, "NICHOLAS_UPDATE_READY_TIMEOUT": "2"}
            result = subprocess.run(
                [sys.executable, "-c", HELPER, "99999999", str(target),
                 str(pending), digest, sys.executable, "0"],
                capture_output=True, timeout=12, env=env)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "old = 'working'\n")
            backups = list(Path(temp).glob("Nicholas.py.backup-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), "old = 'working'\n")
            self.assertIn("завершился до подтверждения", (Path(temp) / "Nicholas-update-error.txt").read_text())
            self.assertFalse(list(Path(temp).glob(".Nicholas-update-ready-*")))

    @unittest.skipIf(sys.platform == "win32", "Helper test uses a Linux background process")
    def test_new_version_without_readiness_rolls_back_after_timeout(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "Nicholas.py"
            target.write_text("old = 'working'\n", encoding="utf-8")
            pending = Path(temp) / "pending"
            pending.write_text("import time\ntime.sleep(30)\n", encoding="utf-8")
            digest = hashlib.sha256(pending.read_bytes()).hexdigest()
            env = {**os.environ, "NICHOLAS_UPDATE_READY_TIMEOUT": "2"}
            result = subprocess.run(
                [sys.executable, "-c", HELPER, "99999999", str(target),
                 str(pending), digest, sys.executable, "0"],
                capture_output=True, timeout=15, env=env)
            self.assertEqual(result.returncode, 1)
            self.assertEqual(target.read_text(encoding="utf-8"), "old = 'working'\n")
            self.assertIn("не подтвердил запуск", (Path(temp) / "Nicholas-update-error.txt").read_text())
            self.assertFalse(list(Path(temp).glob(".Nicholas-update-ready-*")))

    @unittest.skipIf(sys.platform == "win32", "Helper test uses a Linux background process")
    def test_helper_creates_backup_and_restarts(self):
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / "Nicholas.py"
            target.write_text("original", encoding="utf-8")
            pending = Path(temp) / "pending"
            pending.write_text(
                'from pathlib import Path\n'
                'import sys, time\n'
                'token = next(arg.split("=", 1)[1] for arg in sys.argv[1:] '
                'if arg.startswith("--nicholas-update-ready="))\n'
                'Path(__file__).with_suffix(".started").write_text("ok")\n'
                'Path(__file__).with_name(".Nicholas-update-ready-" + token).write_text(token)\n'
                'time.sleep(3)\n'
            )
            digest = hashlib.sha256(pending.read_bytes()).hexdigest()
            subprocess.run([sys.executable, "-c", HELPER, "99999999", str(target),
                            str(pending), digest, sys.executable, "0"], check=True, timeout=12)
            for attempt in range(30):
                if target.with_suffix(".started").exists():
                    break
                time.sleep(0.1)
            self.assertTrue(target.with_suffix(".started").exists())
            backups = list(Path(temp).glob("Nicholas.py.backup-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), "original")


if __name__ == "__main__":
    unittest.main()
