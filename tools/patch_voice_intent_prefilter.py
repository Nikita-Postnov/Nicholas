from __future__ import annotations

import argparse
import ast
import shutil
from datetime import datetime
from pathlib import Path

BEFORE = 'r"громк\\w*|звук\\w*|тиш\\w*|калькулятор\\w*|блокнот\\w*|"'
AFTER = 'r"громк\\w*|звук\\w*|тиш\\w*|калькулятор\\w*|редалькулятор|блокнот\\w*|"'
BEFORE2 = 'r"проводник\\w*|диспетчер\\w*|рабоч\\w*\\s+стол\\w*|"'
AFTER2 = 'r"проводник\\w*|диспетчер\\w*|гугл\\s+хром|кукол\\s+хром|google\\s+chrome|рабоч\\w*\\s+стол\\w*|"'

def patch(source: str) -> tuple[str, bool]:
    if AFTER in source and AFTER2 in source:
        ast.parse(source)
        return source, False
    if source.count(BEFORE) != 1 or source.count(BEFORE2) != 1:
        raise ValueError("Исходный код не соответствует ожидаемой версии.")
    updated = source.replace(BEFORE, AFTER, 1).replace(BEFORE2, AFTER2, 1)
    ast.parse(updated)
    return updated, True

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", nargs="?", default="Nicholas.py")
    args = parser.parse_args()
    path = Path(args.file).resolve()
    source = path.read_text(encoding="utf-8-sig")
    updated, changed = patch(source)
    if not changed:
        print("Фильтр уже обновлён.")
        return
    backup = path.with_name(f"{path.stem}.backup_{datetime.now():%Y%m%d_%H%M%S}{path.suffix}")
    shutil.copy2(path, backup)
    path.write_text(updated, encoding="utf-8")
    print(f"Обновлён: {path}. Резервная копия: {backup}")

if __name__ == "__main__":
    main()
