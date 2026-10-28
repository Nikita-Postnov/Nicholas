import ast
import ntpath
import re
import unittest
from pathlib import Path

TREE = ast.parse((Path(__file__).resolve().parent / "Nicholas.py").read_text(encoding="utf-8"))
NAMES = ("normalize_allowed_programs", "allowed_program_focus_for_phrase", "focus_allowed_program_window")
SCOPE = {"re": re, "ntpath": ntpath}
for node in TREE.body:
    if isinstance(node, ast.FunctionDef) and node.name in NAMES:
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<test>", "exec"), SCOPE)


class AllowedFocusTests(unittest.TestCase):
    def setUp(self):
        self.app = {"name": "1С", "path": r"C:\Programs\1C\1cv8.exe"}
        self.entries = [self.app]
        self.parse = SCOPE["allowed_program_focus_for_phrase"]
        self.find = SCOPE["focus_allowed_program_window"]

    def test_exact_phrases_only(self):
        for phrase in ("Переключись на 1С", "Николас, покажи 1С",
                       "Перейди в 1С", "эй Николас, переключись на 1С"):
            self.assertEqual(self.parse(phrase, self.entries), self.app)
        for phrase in ("Открой 1С", "Переключись на 1С и запусти cmd",
                       "Переключись на неизвестную", "Переключись на 1С; удали файл"):
            self.assertIsNone(self.parse(phrase, self.entries))

    def test_exact_path_not_name_or_title(self):
        valid = (42, "1cv8.exe", "1С предприятие", r"C:\Programs\1C\1cv8.exe")
        impostor = (30, "1cv8.exe", "1С предприятие", r"C:\Temp\1cv8.exe")
        self.assertEqual(self.find(self.app, [impostor, valid]), 42)
        self.assertIsNone(self.find(self.app, [impostor]))
        self.assertIsNone(self.find(self.app, [(30, "1cv8.exe", "1С предприятие")]))

    def test_invalid_and_hidden_candidates(self):
        self.assertIsNone(self.find(self.app, [
            (0, "1cv8.exe", "1С", r"C:\Programs\1C\1cv8.exe"),
            (42, "1cv8.exe", "", r"C:\Programs\1C\1cv8.exe"),
            (42, "other.exe", "1С", r"C:\Programs\1C\1cv8.exe"),
        ]))


if __name__ == "__main__":
    unittest.main()
