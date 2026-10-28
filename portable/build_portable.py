# -*- coding: utf-8 -*-
"""Offline Windows portable build from an existing Choice Runtime.

Does not download packages, alter Launcher, or copy personal NPCore data.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile


BANNED_NAMES = {
    "apps.json", "npcore_link.json", "nicholas.json", "id_rsa", "id_ed25519",
    "credentials.json", "secrets.json", "token.json", ".gitconfig",
}
BANNED_SUFFIXES = {".db", ".db3", ".sqlite", ".sqlite3", ".key", ".pem", ".p12", ".pfx", ".log", ".bak", ".zip"}
BANNED_DIRS = {"__pycache__", ".git", ".ssh", "data", "user-data", "credentials", "secrets"}

LAUNCH_SCRIPT = '''Option Explicit
Dim fs, sh, root, exe, script, env
Set fs = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
root = fs.GetParentFolderName(WScript.ScriptFullName)
exe = fs.BuildPath(fs.BuildPath(root, "Runtime"), "pythonw.exe")
script = fs.BuildPath(root, "Nicholas.py")
If Not fs.FileExists(exe) Then
  MsgBox "Missing Runtime\\pythonw.exe", vbCritical, "Nicholas"
  WScript.Quit 1
End If
Set env = sh.Environment("Process")
env("LAUNCHER_ROOT") = root
env("NICHOLAS_DATA") = fs.BuildPath(fs.BuildPath(root, "Data"), "Nicholas")
env("PYTHONPATH") = ""
env("QT_PLUGIN_PATH") = ""
env("QT_QPA_PLATFORM_PLUGIN_PATH") = ""
sh.CurrentDirectory = root
sh.Run Chr(34) & exe & Chr(34) & " -I " & Chr(34) & script & Chr(34), 0, False
'''

README = '''Nicholas Portable — Windows x64

1. Extract the entire Nicholas_Portable folder, not only Nicholas.py.
2. Double-click Start_Nicholas.vbs. There is no console window.
3. Configure NPCore pairing on this machine using a fresh pairing code.
4. Keep Runtime and Nicholas.py together when moving the folder.
5. If NicholasVoice is included, local wake-by-name recognition also works offline.\n
The archive does NOT include personal settings, tokens, logs or saved sounds.
Token encryption uses Windows DPAPI and is bound to a Windows user profile.
Do not try to migrate npcore_link.json from another account or computer.

This build does not require Choice and does not install Python system-wide.
The normal Nicholas.py in Choice works exactly as before.
This bundle MUST be built on Windows with a complete portable Choice Runtime.
Run portable\\build_portable.py --launcher-root "C:\\...\\Launcher" --out "C:\\...\\Nicholas_Portable.zip".
A successful preflight on the source Windows PC is not equivalent to a real
end-to-end test on the target PC. Copy the archive and test on the target PC.
'''


def _is_forbidden(name: str, *, directory: bool = False) -> bool:
    lower = name.casefold()
    if lower in BANNED_NAMES or lower.startswith(".env"):
        return True
    if directory:
        return lower in BANNED_DIRS
    return Path(lower).suffix in BANNED_SUFFIXES or lower.endswith((".db-wal", ".db-shm", ".sqlite-wal"))


def _assert_no_links(root: Path) -> None:
    if root.is_symlink():
        raise ValueError(f"Symbolic links are not allowed: {root}")
    for base, dirs, files in os.walk(root, followlinks=False):
        for name in dirs + files:
            p = Path(base) / name
            if p.is_symlink():
                raise ValueError(f"Symbolic links are not allowed: {p}")


def _skip_entry(src: str, names: list[str]) -> set[str]:
    folder = Path(src)
    result = set()
    for name in names:
        # CPython embeddable distributions may require this stdlib archive.
        if re.fullmatch(r"python\d{2,3}\.zip", name.casefold()) and folder.name.casefold() == "runtime":
            continue
        if _is_forbidden(name, directory=(folder / name).is_dir()):
            result.add(name)
    return result


def validate_layout(launcher_root: Path, nicholas: Path) -> tuple[Path, Path]:
    root = launcher_root.resolve(strict=True)
    runtime = root / "Runtime"
    if not runtime.is_dir():
        raise ValueError(f"No Runtime folder in {root}")
    if not (runtime / "pythonw.exe").is_file():
        raise ValueError(f"Missing {runtime / 'pythonw.exe'}; Windows GUI Python is required")
    _assert_no_links(runtime)
    if not nicholas.is_file() or nicholas.is_symlink():
        raise ValueError("Nicholas.py not found or is a symbolic link")
    ast.parse(nicholas.read_text(encoding="utf-8-sig"), filename=str(nicholas))
    return root, runtime


def verify_runtime(runtime: Path, *, timeout: int = 35) -> None:
    """Require Python and Qt libraries wholly in the packaged Runtime.

    A Choice installation can contain pythonw.exe without python.exe. Its
    verification must write to a temp file because GUI Python has no console.
    """
    check = '''import pathlib,sys,traceback
status=pathlib.Path(sys.argv[2])
try:
    import PySide6
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QApplication
    root=pathlib.Path(sys.argv[1]).resolve()
    package=pathlib.Path(PySide6.__file__).resolve()
    base=pathlib.Path(sys.base_prefix).resolve()
    assert package.is_relative_to(root), 'PySide6 imported from outside Runtime: '+str(package)
    assert base.is_relative_to(root), 'Python base installation outside Runtime: '+str(base)
    assert (package.parent/'plugins'/'platforms'/'qwindows.dll').is_file(), 'Missing Qt Windows platform plugin'
except BaseException:
    status.write_text('FAILED\\n'+traceback.format_exc(), encoding='utf-8')
    raise
else:
    status.write_text('OK: Python and PySide6 live inside Runtime', encoding='utf-8')
'''
    exe = runtime / "python.exe"
    if not exe.is_file():
        exe = runtime / "pythonw.exe"
    with tempfile.TemporaryDirectory(prefix="nicholas_verify_") as temp:
        marker = Path(temp) / "result.txt"
        result = subprocess.run(
            [str(exe), "-I", "-c", check, str(runtime), str(marker)],
            capture_output=True, text=True, timeout=timeout, cwd=runtime,
            env={k: v for k, v in os.environ.items() if k.upper() not in {
                "PYTHONPATH", "PYTHONHOME", "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH"}},
            check=False,
        )
        report = marker.read_text(encoding="utf-8") if marker.is_file() else "No verification output; runtime may be broken"
        if result.returncode or not report.startswith("OK:"):
            raise ValueError("Runtime is not self-contained:\n" + (report + "\n" + result.stdout + result.stderr)[-4000:])


def _hash(file: Path) -> str:
    dig = hashlib.sha256()
    with file.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            dig.update(block)
    return dig.hexdigest()


MANIFEST_FILENAME = "portable-manifest.json"
MANIFEST_SCHEMA = 1


def make_portable_manifest(stage: Path) -> dict:
    """Manifest contains only deployable files and excludes all mutable user data."""
    files = []
    for path in sorted(stage.rglob("*")):
        if not path.is_file() or path.relative_to(stage).as_posix() == MANIFEST_FILENAME:
            continue
        relative = path.relative_to(stage).as_posix()
        if relative == "Data" or relative.startswith("Data/"):
            raise ValueError("Personal data cannot be included in a portable update")
        if path.is_symlink():
            raise ValueError("Portable update manifest cannot include symlinks")
        files.append({"path": relative, "size": path.stat().st_size,
                      "sha256": _hash(path)})
    if not files or len(files) > 20000:
        raise ValueError("Invalid number of portable files")
    return {"schema": MANIFEST_SCHEMA, "package": "Nicholas_Portable",
            "files": files}


def verify_portable_manifest(archive: zipfile.ZipFile) -> dict:
    """Verify every packaged file against the manifest; this is not a signature."""
    prefix = "Nicholas_Portable/"
    name = prefix + MANIFEST_FILENAME
    all_names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
    if len(all_names) != len(set(all_names)):
        raise ValueError("Portable archive contains duplicate entries")
    if name not in all_names:
        raise ValueError("Portable archive is missing its component manifest")
    info = archive.getinfo(name)
    if info.file_size > 5 * 1024 * 1024:
        raise ValueError("Portable component manifest is too large")
    try:
        manifest = json.loads(archive.read(name).decode("utf-8"))
    except (ValueError, UnicodeError) as exc:
        raise ValueError("Invalid Portable component manifest") from exc
    if (not isinstance(manifest, dict) or type(manifest.get("schema")) is not int
            or manifest["schema"] != MANIFEST_SCHEMA
            or manifest.get("package") != "Nicholas_Portable"
            or not isinstance(manifest.get("files"), list)
            or not 1 <= len(manifest["files"]) <= 20000):
        raise ValueError("Unsupported Portable manifest")
    expected = set()
    for entry in manifest["files"]:
        if not isinstance(entry, dict):
            raise ValueError("Invalid Portable manifest file entry")
        relative, digest, size = entry.get("path"), entry.get("sha256"), entry.get("size")
        if (not isinstance(relative, str) or not relative or
                relative.startswith("/") or "\\" in relative or
                any(part in ("", ".", "..") for part in relative.split("/")) or
                relative.startswith("Data/") or relative == "Data" or
                relative == MANIFEST_FILENAME or
                not isinstance(digest, str) or len(digest) != 64 or
                any(c not in "0123456789abcdef" for c in digest) or
                type(size) is not int or not 0 <= size <= 8 * 1024**3):
            raise ValueError("Unsafe Portable manifest entry")
        full = prefix + relative
        if full in expected or full not in all_names:
            raise ValueError("Missing or duplicated Portable component")
        expected.add(full)
        entry_info = archive.getinfo(full)
        if entry_info.file_size != size:
            raise ValueError("Portable component size mismatch: " + relative)
        calc = hashlib.sha256()
        with archive.open(entry_info) as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                calc.update(block)
        if calc.hexdigest() != digest:
            raise ValueError("Portable component checksum mismatch: " + relative)
    if set(all_names) != expected | {name}:
        raise ValueError("Portable archive contains unlisted components")
    if not {prefix + "Nicholas.py", prefix + "Runtime/pythonw.exe"} <= expected:
        raise ValueError("Portable manifest does not include required launch files")
    return manifest



def build(launcher_root: Path, nicholas: Path, output: Path, *, preflight: bool = True) -> tuple[Path, str]:
    root, runtime = validate_layout(launcher_root, nicholas)
    if sys.platform != "win32" and preflight:
        raise ValueError("Run this builder on Windows, where the Choice Runtime can be verified")
    if preflight:
        verify_runtime(runtime)
    out = output.absolute()
    if out.suffix.casefold() != ".zip":
        raise ValueError("Output must be a .zip file")
    if out == nicholas.resolve() or out.is_relative_to(runtime) or out.is_relative_to(root / "Data"):
        raise ValueError("Output is inside the source Runtime or Data folder")
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(f"Refusing to overwrite an existing archive: {out}")
    with tempfile.TemporaryDirectory(prefix="nicholas_portable_") as tmp:
        stage = Path(tmp) / "Nicholas_Portable"
        stage.mkdir()
        source_sha = _hash(nicholas)
        shutil.copy2(nicholas, stage / "Nicholas.py")
        if _hash(stage / "Nicholas.py") != source_sha:
            raise OSError("Nicholas.py copy failed integrity check")
        shutil.copytree(runtime, stage / "Runtime", ignore=_skip_entry)
        voice = nicholas.parent / "NicholasVoice"
        if voice.exists():
            if (not voice.is_dir() or voice.is_symlink() or
                    not (voice / "vendor" / "vosk" / "__init__.py").is_file() or
                    not (voice / "vosk-model-small-ru-0.22" / "am" / "final.mdl").is_file()):
                raise ValueError("NicholasVoice is incomplete or unsafe")
            _assert_no_links(voice)
            shutil.copytree(voice, stage / "NicholasVoice", ignore=_skip_entry)
        (stage / "Start_Nicholas.vbs").write_text(LAUNCH_SCRIPT, encoding="utf-16")
        (stage / "README_PORTABLE.txt").write_text(README, encoding="utf-8-sig")
        manifest = make_portable_manifest(stage)
        (stage / MANIFEST_FILENAME).write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (stage / "Data" / "Nicholas").mkdir(parents=True)
        fd, tmp_zip = tempfile.mkstemp(prefix="nicholas_", suffix=".zip", dir=out.parent)
        os.close(fd)
        try:
            with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=1, allowZip64=True) as zf:
                for p in sorted(stage.rglob("*")):
                    if p.is_file():
                        zf.write(p, p.relative_to(stage.parent).as_posix())
            #НП: ZIP должен быть закрыт до чтения: проверка при активной
            #НП: записи может выдавать ложную ошибку CRC для Nicholas.py.
            with zipfile.ZipFile(tmp_zip, "r", allowZip64=True) as check:
                broken = check.testzip()
                if broken is not None:
                    raise OSError("ZIP archive integrity error: " + broken)
                if "Nicholas_Portable/Runtime/pythonw.exe" not in check.namelist():
                    raise OSError("Runtime/pythonw.exe missing from finished archive")
                if hashlib.sha256(check.read("Nicholas_Portable/Nicholas.py")).hexdigest() != source_sha:
                    raise OSError("Nicholas.py checksum mismatch inside finished archive")
                verify_portable_manifest(check)
            os.replace(tmp_zip, out)
        finally:
            if os.path.exists(tmp_zip):
                os.unlink(tmp_zip)
    return out, source_sha


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Create a self-contained Nicholas archive from local Choice Runtime")
    parser.add_argument("--launcher-root", type=Path, required=True, help="Path to existing Launcher folder containing Runtime")
    parser.add_argument("--nicholas", type=Path, default=None, help="Nicholas.py; defaults to Launcher/Nicholas.py")
    parser.add_argument("--out", type=Path, default=None, help="Destination ZIP, default: next to Launcher")
    parser.add_argument("--report-file", type=Path, default=None, help="Write human-readable results for GUI Python launchers")
    args = parser.parse_args(argv)
    root = args.launcher_root
    source = args.nicholas or root / "Nicholas.py"
    out = args.out or root.parent / "Nicholas_Portable.zip"
    try:
        location, digest = build(root, source, out)
    except (OSError, ValueError, SyntaxError, subprocess.TimeoutExpired) as exc:
        message = f"Portable build failed: {exc}"
        if args.report_file:
            args.report_file.write_text(message, encoding="utf-8")
        print(message, file=sys.stderr)
        return 1
    message = (f"Created: {location}\nNicholas.py SHA256: {digest}\n"
               "Only program files; NPCore pairing must be repeated on a new PC")
    if args.report_file:
        args.report_file.write_text(message, encoding="utf-8")
    print(message)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
