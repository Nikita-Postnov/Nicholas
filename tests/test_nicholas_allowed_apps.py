"""Approved Windows applications support local EXE and explicitly selected PYW."""
import ast
import ntpath
from pathlib import Path
import tempfile
import re
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))
FUNCS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
CHAT = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
ALLOWED_UI = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                  and n.name == "NicholasAllowedProgramsDialog")


def exec_functions():
    ns = {"ntpath": ntpath, "re": re, "Path": Path}
    funcs = [FUNCS[name] for name in (
        "normalize_allowed_programs", "allowed_program_for_phrase",
        "approved_program_launch_argv")]
    exec(compile(ast.fix_missing_locations(ast.Module(body=funcs, type_ignores=[])),
                 "<allowed-apps>", "exec"), ns)
    return ns


class FakeExePath:
    def __init__(self, name):
        self.name = name
        self.parent = "C:\\Applications"

    def __str__(self):
        return self.name

    def is_file(self):
        return True

    def is_symlink(self):
        return False


class Messages:
    class StandardButton:
        Yes = 1
        No = 0


class AllowedApplicationTests(unittest.TestCase):
    def setUp(self):
        self.ns = exec_functions()
        self.apps = [
            {"name": "1С", "path": "C:\\Program Files\\1cv8\\1cv8.exe"},
            {"name": "VS Code", "path": "D:\\Tools\\VSCode\\Code.exe"},
        ]

    def test_two_explicit_names_and_no_arbitrary_text_execution(self):
        parse = self.ns["allowed_program_for_phrase"]
        expected = [
            ("Открой 1С", "1С"),
            ("Николас, запусти VS Code!", "VS Code"),
            ("Эй Николас, пожалуйста открой 1С", "1С"),
        ]
        for phrase, name in expected:
            self.assertEqual(parse(phrase, self.apps)["name"], name)
        for phrase in (
            "Открой C:\\Windows\\System32\\cmd.exe",
            "Запусти PowerShell",
            "Открой 1С и удали файлы",
            "Переключись на 1С",
            "Открой 1С; запусти cmd",
            "Николас, расскажи про VS Code",
            "Поставь видео на паузу",
        ):
            self.assertIsNone(parse(phrase, self.apps), phrase)

    def test_rejects_unc_relative_ads_arguments_and_duplicate_aliases(self):
        normalize = self.ns["normalize_allowed_programs"]
        invalid = [
            {"name": "UNC", "path": "\\\\server\\share\\bad.exe"},
            {"name": "relative", "path": "tools\\app.exe"},
            {"name": "Device", "path": "\\\\?\\C:\\app.exe"},
            {"name": "ADS", "path": "C:\\Tools\\app:evil.exe"},
            {"name": "Parameters", "path": 'C:\\Tools\\app.exe --admin'},
            {"name": "Pipe", "path": "C:\\Tools\\test|evil.exe"},
            {"name": "Shell", "path": "C:\\Windows\\System32\\cmd.exe /c del"},
            {"name": "Shell direct", "path": "C:\\Windows\\System32\\cmd.exe"},
            {"name": "Bad alias !", "path": "C:\\Tools\\legit.exe"},
            {"name": "Script PY", "path": "C:\\Tools\\script.py"},
            {"name": "Batch", "path": "C:\\Tools\\start.bat"},
            {"name": "PowerShell script", "path": "C:\\Tools\\run.ps1"},
            {"name": "UNC script", "path": "\\\\server\\share\\app.pyw"},
            {"name": "Relative PYW", "path": "relative\\app.pyw"},
            {"name": "PYW with args", "path": "C:\\Tools\\app.pyw --privileged"},
        ]
        self.assertEqual(normalize(invalid), [])
        self.assertEqual(len(normalize(self.apps + [{"name": "1с", "path": "D:\\evil.exe"}])), 2)
        self.assertEqual(len(normalize(self.apps * 50)), 2)

    def test_execution_cancel_never_spawns_exe(self):
        launches = Mock()
        ns = dict(self.ns)
        ns.update({
            "Path": FakeExePath,
            "RUNTIME_DIR": Path("C:/Launcher/Runtime"),
            "subprocess": SimpleNamespace(Popen=launches),
            "IS_WIN": True, "CREATE_NO_WINDOW": 0x08000000,
            "russian_question": Mock(return_value=Messages.StandardButton.No),
            "QMessageBox": Messages,
        })
        node = next(n for n in APP.body if isinstance(n, ast.FunctionDef)
                    and n.name == "run_allowed_program_command")
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                     "<run-approved-exe>", "exec"), ns)
        app = SimpleNamespace(state={"allowed_programs": self.apps})
        dlg = SimpleNamespace(status=Mock(), transcript=Mock(), edit=Mock(), _task_focus={"kind": "tasks"})
        result = ns[node.name](app, "Открой 1С", dlg)
        self.assertEqual(result, "Запуск программы отменён.")
        launches.assert_not_called()
        self.assertIsNone(dlg._task_focus)

    def test_accepted_run_uses_exact_approved_exe_without_shell(self):
        launches = Mock()
        confirmation = Mock(return_value=Messages.StandardButton.Yes)
        ns = dict(self.ns)
        ns.update({
            "Path": FakeExePath,
            "RUNTIME_DIR": Path("C:/Launcher/Runtime"),
            "subprocess": SimpleNamespace(Popen=launches),
            "IS_WIN": True, "CREATE_NO_WINDOW": 0x08000000,
            "russian_question": confirmation,
            "QMessageBox": Messages,
        })
        node = next(n for n in APP.body if isinstance(n, ast.FunctionDef)
                    and n.name == "run_allowed_program_command")
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                     "<run-approved-exe>", "exec"), ns)
        app = SimpleNamespace(state={"allowed_programs": self.apps})
        dlg = SimpleNamespace(status=Mock(), transcript=Mock(), edit=Mock(), _task_focus=None)
        ns[node.name](app, "Запусти VS Code", dlg)
        launches.assert_called_once_with(["D:\\Tools\\VSCode\\Code.exe"], shell=False,
                                         cwd="C:\\Applications", close_fds=True,
                                         creationflags=0x08000000)
        self.assertIn("D:\\Tools\\VSCode\\Code.exe", confirmation.call_args.args[2])

    def test_pyw_added_only_as_explicit_approved_program(self):
        entry = {"name": "Choice", "path": r"D:\\CODE\\Launcher\\Choice.pyw",
                 "aliases": ["чойс", "выбор программ"]}
        self.assertEqual(self.ns["normalize_allowed_programs"]([entry]), [entry])
        self.assertEqual(
            self.ns["allowed_program_for_phrase"]("Ник, открой чойс", [entry]), entry
        )
        self.assertIsNone(self.ns["allowed_program_for_phrase"]("запусти arbitrary.pyw", [entry]))

    def test_portable_pythonw_launch_without_shell_or_file_associations(self):
        with tempfile.TemporaryDirectory() as temp:
            runtime = Path(temp)
            script = Path(r"D:\\CODE\\Launcher\\Choice.pyw")
            helper = self.ns["approved_program_launch_argv"]
            with self.assertRaisesRegex(OSError, "Runtime"):
                helper(script, runtime)
            pythonw = runtime / "pythonw.exe"
            pythonw.write_bytes(b"portable runtime placeholder")
            self.assertEqual(helper(script, runtime), [str(pythonw), str(script)])
            self.assertEqual(helper(Path(r"C:\\Apps\\tool.exe"), runtime),
                             [r"C:\\Apps\\tool.exe"])
            self.assertEqual(helper(Path(r"C:\\Apps\\tool.EXE"), runtime),
                             [r"C:\\Apps\\tool.EXE"])

    def test_desktop_menu_and_chat_and_wake_handling(self):
        menu = next(n for n in APP.body if isinstance(n, ast.FunctionDef) and n.name == "build_menu")
        self.assertIn("Разрешённые программы…", ast.unparse(menu))
        handler = next(n for n in CHAT.body if isinstance(n, ast.FunctionDef)
                       and n.name == "_handle_pc_command")
        self.assertIn("run_allowed_program_command", ast.unparse(handler))
        wake = next(n for n in APP.body if isinstance(n, ast.FunctionDef)
                    and n.name == "_on_wake_detected")
        self.assertIn("allowed_program_for_phrase(", ast.unparse(wake))
        dialog_text = ast.unparse(ALLOWED_UI)
        self.assertIn("QFileDialog.getOpenFileName(", dialog_text)
        self.assertIn("*.pyw", dialog_text)
        self.assertIn("Добавить EXE / PYW", dialog_text)
        self.assertIn("approved_program_launch_argv", ast.unparse(
            next(n for n in APP.body if isinstance(n, ast.FunctionDef)
                 and n.name == "run_allowed_program_command")))
        self.assertIn("approved_program_launch_argv", ast.unparse(wake))
        self.assertIn("russian_text_input(", dialog_text)
        self.assertIn("self.app._set('allowed_programs'", dialog_text)


if __name__ == "__main__":
    unittest.main()
