from __future__ import annotations

import argparse
import ast
import shutil
from datetime import datetime
from pathlib import Path

REPLACEMENTS = (
    ('"гугл хром": ("chrome.exe",),', '"гугл хром": ("chrome.exe",),\n    "кукол хром": ("chrome.exe",),'),
    ('"google chrome": ("google chrome", "гугл хром", "хром", "chrome", "google", "гугл"),',
     '"google chrome": ("google chrome", "гугл хром", "кукол хром", "хром", "chrome", "google", "гугл"),'),
    ('("google chrome", "гугл хром", "хром", "chrome", "google", "гугл"),',
     '("google chrome", "гугл хром", "кукол хром", "хром", "chrome", "google", "гугл"),'),
)


def patch(source: str) -> tuple[str, bool]:
    new_source = source
    changed = False
    for before, after in REPLACEMENTS:
        if after in new_source:
            continue
        if new_source.count(before) != 1:
            raise ValueError(f"Не найден уникальный участок: {before}")
        new_source = new_source.replace(before, after, 1)
        changed = True
    ast.parse(new_source)
    return new_source, changed


def main():
    parser = argparse.ArgumentParser(description="Добавляет псевдоним кукол хром")
    parser.add_argument("file", nargs="?", default="Nicholas.py")
    args = parser.parse_args()
    path = Path(args.file).resolve()
    source = path.read_text(encoding="utf-8-sig")
    result, changed = patch(source)
    if not changed:
        print("Псевдоним уже добавлен.")
        return
    backup = path.with_name(f"{path.stem}.backup_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}")
    shutil.copy2(path, backup)
    try:
        path.write_text(result, encoding="utf-8")
    except Exception:
        shutil.copy2(backup, path)
        raise
    print(f"Исправлено: {path}\nРезервная копия: {backup}")


if __name__ == "__main__":
    main()
