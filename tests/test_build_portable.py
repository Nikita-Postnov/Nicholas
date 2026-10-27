# -*- coding: utf-8 -*-
import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location("build_portable", Path(__file__).resolve().parents[1] / "portable" / "build_portable.py")
portable = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(portable)


class PortableBuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.root = self.base / "Launcher"
        self.runtime = self.root / "Runtime"
        self.runtime.mkdir(parents=True)
        (self.root / "Nicholas.py").write_text("print('portable')\n", encoding="utf-8")
        for exe in ("python.exe", "pythonw.exe"):
            (self.runtime / exe).write_bytes(b"stub")
        (self.runtime / "python312.dll").write_bytes(b"dll")
        (self.runtime / "python312.zip").write_bytes(b"zip runtime standard library")
        pyside = self.runtime / "Lib" / "site-packages" / "PySide6" / "plugins" / "platforms"
        pyside.mkdir(parents=True)
        (pyside / "qwindows.dll").write_bytes(b"qt")
        (self.runtime / "apps.json").write_text('{"C:/OLD/secret.py":"old"}', encoding="utf-8")
        (self.runtime / "api.key").write_text("secret", encoding="utf-8")
        (self.runtime / "npcore_link.json").write_text("secret", encoding="utf-8")
        (self.runtime / "token.sqlite3").write_text("secret", encoding="utf-8")
        (self.runtime / ".env.local").write_text("secret", encoding="utf-8")
        (self.runtime / "__pycache__").mkdir()
        (self.runtime / "__pycache__" / "mod.pyc").write_bytes(b"secret")
        (self.root / "Data" / "Nicholas").mkdir(parents=True)
        (self.root / "Data" / "Nicholas" / "npcore_link.json").write_text("actual-private-token", encoding="utf-8")
        (self.root / "Data" / "Nicholas" / "nicholas.json").write_text("personal-settings", encoding="utf-8")

    def test_build_offline_without_existing_settings(self):
        path = self.base / "Nicholas_Portable.zip"
        created, digest = portable.build(self.root, self.root / "Nicholas.py", path, preflight=False)
        self.assertEqual(created, path)
        self.assertEqual(digest, portable._hash(self.root / "Nicholas.py"))
        with zipfile.ZipFile(path) as zf:
            self.assertIsNone(zf.testzip())
            names = set(zf.namelist())
            self.assertIn("Nicholas_Portable/Nicholas.py", names)
            self.assertIn("Nicholas_Portable/Runtime/python.exe", names)
            self.assertIn("Nicholas_Portable/Runtime/pythonw.exe", names)
            self.assertIn("Nicholas_Portable/Runtime/python312.dll", names)
            self.assertIn("Nicholas_Portable/Runtime/python312.zip", names)
            self.assertIn("Nicholas_Portable/Runtime/Lib/site-packages/PySide6/plugins/platforms/qwindows.dll", names)
            self.assertIn("Nicholas_Portable/Start_Nicholas.vbs", names)
            self.assertIn("Nicholas_Portable/README_PORTABLE.txt", names)
            self.assertFalse(any("npcore_link.json" in name or "apps.json" in name or "token.sqlite3" in name or name.endswith("api.key") or ".env" in name or "__pycache__" in name for name in names))
            self.assertNotIn("actual-private-token", b"".join(zf.read(name) for name in names if name.endswith(".json")).decode("utf-8"))
            self.assertEqual(zf.read("Nicholas_Portable/Nicholas.py"), (self.root / "Nicholas.py").read_bytes())
            vbs = zf.read("Nicholas_Portable/Start_Nicholas.vbs").decode("utf-16")
            self.assertIn('env("NICHOLAS_DATA")', vbs)
            self.assertIn("pythonw.exe", vbs)
            self.assertIn(" -I ", vbs)
            self.assertIn("Chr(34)", vbs)

    def test_does_not_modify_source(self):
        original = (self.runtime / "apps.json").read_bytes()
        portable.build(self.root, self.root / "Nicholas.py", self.base / "bundle.zip", preflight=False)
        self.assertEqual((self.runtime / "apps.json").read_bytes(), original)
        self.assertEqual((self.root / "Data" / "Nicholas" / "npcore_link.json").read_text(), "actual-private-token")

    def test_refuses_to_overwrite(self):
        archive = self.base / "existing.zip"
        archive.write_bytes(b"do-not-touch")
        with self.assertRaises(FileExistsError):
            portable.build(self.root, self.root / "Nicholas.py", archive, preflight=False)
        self.assertEqual(archive.read_bytes(), b"do-not-touch")

    def test_refuses_missing_pythonw(self):
        (self.runtime / "pythonw.exe").unlink()
        with self.assertRaisesRegex(ValueError, "pythonw.exe"):
            portable.build(self.root, self.root / "Nicholas.py", self.base / "bundle.zip", preflight=False)

    def test_refuses_syntax_error(self):
        (self.root / "Nicholas.py").write_text("if True print('bad')")
        with self.assertRaises(SyntaxError):
            portable.build(self.root, self.root / "Nicholas.py", self.base / "bundle.zip", preflight=False)

    def test_refuses_runtime_symlink(self):
        target = self.base / "sensitive.txt"
        target.write_text("private", encoding="utf-8")
        link = self.runtime / "private.txt"
        try:
            link.symlink_to(target)
        except OSError:
            self.skipTest("symbolic links not available")
        with self.assertRaisesRegex(ValueError, "Symbolic links"):
            portable.build(self.root, self.root / "Nicholas.py", self.base / "bundle.zip", preflight=False)

    def test_requires_runtime_validation_on_normal_build(self):
        with patch.object(portable, "verify_runtime") as verify:
            with patch.object(portable.sys, "platform", "win32"):
                portable.build(self.root, self.root / "Nicholas.py", self.base / "bundle.zip")
            verify.assert_called_once_with(self.runtime)

    def test_prohibits_destination_under_data(self):
        with self.assertRaises(ValueError):
            portable.build(self.root, self.root / "Nicholas.py", self.root / "Data" / "bundle.zip", preflight=False)

    def test_preflight_python_invocation(self):
        fake = type("Proc", (), {"returncode": 0, "stdout": "OK", "stderr": ""})()
        with patch.object(portable.subprocess, "run", return_value=fake) as run:
            portable.verify_runtime(self.runtime)
        args = run.call_args.args[0]
        self.assertEqual(args[1], "-I")
        self.assertIn("PySide6", args[3])
        self.assertEqual(Path(args[0]), self.runtime / "python.exe")
        self.assertEqual(Path(args[4]), self.runtime)

    def test_preflight_failure_is_clear(self):
        fake = type("Proc", (), {"returncode": 1, "stdout": "", "stderr": "missing PySide6"})()
        with patch.object(portable.subprocess, "run", return_value=fake):
            with self.assertRaisesRegex(ValueError, "missing PySide6"):
                portable.verify_runtime(self.runtime)

    def test_private_suffixes_rejected(self):
        for name in ("npcore_link.json", "backup.P12", "database.DB", ".env", ".env.local", "session.sqlite3", "sqlite.db-wal"):
            self.assertTrue(portable._is_forbidden(name), name)
        self.assertFalse(portable._is_forbidden("qwindows.dll"))
        self.assertFalse(portable._is_forbidden("qt.conf"))


if __name__ == "__main__":
    unittest.main()
