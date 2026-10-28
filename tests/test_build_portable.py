# -*- coding: utf-8 -*-
import importlib.util
import json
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
            self.assertIn("Nicholas_Portable/portable-manifest.json", names)
            manifest = portable.verify_portable_manifest(zf)
            self.assertEqual(manifest["schema"], 1)
            self.assertEqual(manifest["package"], "Nicholas_Portable")
            files = {item["path"]: item for item in manifest["files"]}
            self.assertEqual(files["Nicholas.py"]["sha256"], digest)
            self.assertIn("Runtime/pythonw.exe", files)
            self.assertIn("Runtime/python312.zip", files)
            self.assertNotIn("Data/Nicholas/npcore_link.json", files)
            self.assertFalse(any("npcore_link.json" in name or "apps.json" in name or "token.sqlite3" in name or name.endswith("api.key") or ".env" in name or "__pycache__" in name for name in names))
            self.assertNotIn("actual-private-token", b"".join(zf.read(name) for name in names if name.endswith(".json")).decode("utf-8"))
            self.assertEqual(zf.read("Nicholas_Portable/Nicholas.py"), (self.root / "Nicholas.py").read_bytes())
            vbs = zf.read("Nicholas_Portable/Start_Nicholas.vbs").decode("utf-16")
            self.assertIn('env("NICHOLAS_DATA")', vbs)
            self.assertIn("pythonw.exe", vbs)
            self.assertIn(" -I ", vbs)
            self.assertIn("Chr(34)", vbs)

    def test_manifest_rejects_tampered_payload_with_valid_zip_crc(self):
        original = self.base / "original.zip"
        tampered = self.base / "tampered.zip"
        portable.build(self.root, self.root / "Nicholas.py", original, preflight=False)
        with zipfile.ZipFile(original) as src, zipfile.ZipFile(tampered, "w") as dest:
            for item in src.infolist():
                if item.is_dir():
                    continue
                payload = src.read(item.filename)
                if item.filename == "Nicholas_Portable/Runtime/pythonw.exe":
                    payload = b"attacker modified file, still valid CRC"
                dest.writestr(item.filename, payload)
        with zipfile.ZipFile(tampered) as src:
            self.assertIsNone(src.testzip())
            with self.assertRaisesRegex(ValueError, "size mismatch|checksum mismatch"):
                portable.verify_portable_manifest(src)

    def test_manifest_rejects_traversal_and_does_not_include_secrets(self):
        original = self.base / "original.zip"
        tampered = self.base / "unsafe.zip"
        portable.build(self.root, self.root / "Nicholas.py", original, preflight=False)
        manifest_name = "Nicholas_Portable/portable-manifest.json"
        with zipfile.ZipFile(original) as src, zipfile.ZipFile(tampered, "w") as dest:
            for item in src.infolist():
                if item.is_dir():
                    continue
                payload = src.read(item.filename)
                if item.filename == manifest_name:
                    manifest = json.loads(payload)
                    manifest["files"][0]["path"] = "../escape.py"
                    payload = json.dumps(manifest).encode("utf-8")
                dest.writestr(item.filename, payload)
        with zipfile.ZipFile(tampered) as src:
            with self.assertRaisesRegex(ValueError, "Unsafe"):
                portable.verify_portable_manifest(src)
        with zipfile.ZipFile(original) as src:
            manifest = portable.verify_portable_manifest(src)
            whole = json.dumps(manifest)
            for name in ("npcore_link.json", "nicholas.json", "api.key",
                         "actual-private-token", "personal-settings"):
                self.assertNotIn(name, whole)

    def test_manifest_rejects_extra_unlisted_payload(self):
        original = self.base / "original.zip"
        tampered = self.base / "extra.zip"
        portable.build(self.root, self.root / "Nicholas.py", original, preflight=False)
        with zipfile.ZipFile(original) as src, zipfile.ZipFile(tampered, "w") as dest:
            for item in src.infolist():
                if not item.is_dir():
                    dest.writestr(item.filename, src.read(item.filename))
            dest.writestr("Nicholas_Portable/extra.exe", "unexpected")
        with zipfile.ZipFile(tampered) as src:
            with self.assertRaisesRegex(ValueError, "unlisted components"):
                portable.verify_portable_manifest(src)

    def test_portable_includes_local_voice_assets_not_private_data(self):
        voice = self.root / "NicholasVoice"
        model = voice / "vosk-model-small-ru-0.22" / "am"
        model.mkdir(parents=True)
        (model / "final.mdl").write_bytes(b"example-model")
        module = voice / "vendor" / "vosk"
        module.mkdir(parents=True)
        (module / "__init__.py").write_text("stub", encoding="utf-8")
        (voice / "api.key").write_text("do-not-copy", encoding="utf-8")
        archive = self.base / "bundle.zip"
        portable.build(self.root, self.root / "Nicholas.py", archive, preflight=False)
        with zipfile.ZipFile(archive) as zf:
            names = set(zf.namelist())
            self.assertIn("Nicholas_Portable/NicholasVoice/vendor/vosk/__init__.py", names)
            self.assertIn("Nicholas_Portable/NicholasVoice/vosk-model-small-ru-0.22/am/final.mdl", names)
            self.assertFalse(any(n.endswith("api.key") for n in names))
            self.assertFalse(any("/Data/Nicholas/npcore_link.json" in n for n in names))

    def test_portable_rejects_partial_voice_assets(self):
        voice = self.root / "NicholasVoice"
        voice.mkdir()
        with self.assertRaisesRegex(ValueError, "NicholasVoice"):
            portable.build(self.root, self.root / "Nicholas.py", self.base / "bundle.zip", preflight=False)

    def test_zip_integrity_is_checked_after_writer_closes(self):
        archive = self.base / "finished.zip"
        original = zipfile.ZipFile.testzip
        verified_modes = []

        def checked(zip_file):
            verified_modes.append(zip_file.mode)
            self.assertEqual(zip_file.mode, "r", "ZIP integrity must be checked after write completes")
            return original(zip_file)

        with patch.object(zipfile.ZipFile, "testzip", checked):
            portable.build(self.root, self.root / "Nicholas.py", archive, preflight=False)

        self.assertEqual(verified_modes, ["r"])
        with zipfile.ZipFile(archive, "r") as finished:
            self.assertIsNone(finished.testzip())
            self.assertEqual(finished.read("Nicholas_Portable/Nicholas.py"),
                             (self.root / "Nicholas.py").read_bytes())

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

        def verify(args, **kwargs):
            Path(args[-1]).write_text("OK: PySide6 verified", encoding="utf-8")
            return fake

        with patch.object(portable.subprocess, "run", side_effect=verify) as run:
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

    def test_pythonw_only_runtime_is_accepted(self):
        (self.runtime / "python.exe").unlink()
        path, _ = portable.build(self.root, self.root / "Nicholas.py", self.base / "bundle.zip", preflight=False)
        with zipfile.ZipFile(path) as zf:
            self.assertIn("Nicholas_Portable/Runtime/pythonw.exe", zf.namelist())
            self.assertNotIn("Nicholas_Portable/Runtime/python.exe", zf.namelist())

    def test_pythonw_only_preflight_uses_file_report(self):
        (self.runtime / "python.exe").unlink()
        fake = type("Proc", (), {"returncode": 0, "stdout": "", "stderr": ""})()

        def write_report(args, **kwargs):
            Path(args[-1]).write_text("OK: Python and PySide6 live inside Runtime", encoding="utf-8")
            return fake

        with patch.object(portable.subprocess, "run", side_effect=write_report) as run:
            portable.verify_runtime(self.runtime)
        self.assertEqual(Path(run.call_args.args[0][0]), self.runtime / "pythonw.exe")

    def test_preflight_requires_report_even_with_zero_exit_code(self):
        fake = type("Proc", (), {"returncode": 0, "stdout": "", "stderr": ""})()
        with patch.object(portable.subprocess, "run", return_value=fake):
            with self.assertRaisesRegex(ValueError, "No verification output"):
                portable.verify_runtime(self.runtime)

    def test_report_file_success_and_failure(self):
        report = self.base / "build_result.txt"
        archive = self.base / "bundle.zip"
        with patch.object(portable.sys, "platform", "win32"), patch.object(portable, "verify_runtime"):
            self.assertEqual(portable.main(["--launcher-root", str(self.root), "--out", str(archive), "--report-file", str(report)]), 0)
        self.assertTrue(archive.is_file())
        self.assertIn("Created:", report.read_text(encoding="utf-8"))
        with patch.object(portable.sys, "platform", "win32"), patch.object(portable, "verify_runtime"):
            self.assertEqual(portable.main(["--launcher-root", str(self.root), "--out", str(archive), "--report-file", str(report)]), 1)
        self.assertIn("Refusing to overwrite", report.read_text(encoding="utf-8"))

    def test_preflight_inline_python_compiles(self):
        import ast
        from pathlib import Path
        tree = ast.parse(Path(portable.__file__).read_text(encoding="utf-8"))
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "verify_runtime")
        assignment = next(node for node in ast.walk(fn) if isinstance(node, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "check" for t in node.targets))
        inline_code = ast.literal_eval(assignment.value)
        compile(inline_code, "<portable-preflight>", "exec")
        self.assertIn("FAILED\\n", inline_code)

    def test_private_suffixes_rejected(self):
        for name in ("npcore_link.json", "backup.P12", "database.DB", ".env", ".env.local", "session.sqlite3", "sqlite.db-wal"):
            self.assertTrue(portable._is_forbidden(name), name)
        self.assertFalse(portable._is_forbidden("qwindows.dll"))
        self.assertFalse(portable._is_forbidden("qt.conf"))


if __name__ == "__main__":
    unittest.main()
