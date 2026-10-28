import ast
import ntpath
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
names = {"normalize_allowed_programs", "allowed_program_for_phrase", "allowed_program_focus_for_phrase"}
nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
ns = {"re": re, "ntpath": ntpath}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "Nicholas.py", "exec"), ns)


class ProgramAliasCollisionTests(unittest.TestCase):
    def setUp(self):
        self.entries = [
            {"name": "Google Chrome", "path": "C:\\Apps\\chrome.exe",
             "aliases": ["браузер", "для работы"]},
            {"name": "Firefox", "path": "C:\\Apps\\firefox.exe",
             "aliases": ["браузер", "для дома"]},
        ]

    def test_shared_synonym_does_not_choose_first_program(self):
        self.assertIsNone(ns["allowed_program_for_phrase"]("открой браузер", self.entries))
        self.assertIsNone(ns["allowed_program_focus_for_phrase"]("покажи браузер", self.entries))

    def test_distinct_synonym_launch_and_focus(self):
        self.assertEqual(
            ns["allowed_program_for_phrase"]("Николас, открой для работы", self.entries)["name"],
            "Google Chrome")
        self.assertEqual(
            ns["allowed_program_focus_for_phrase"]("покажи для дома", self.entries)["name"],
            "Firefox")

    def test_unknown_name_not_routed(self):
        self.assertIsNone(ns["allowed_program_for_phrase"]("открой неизвестное", self.entries))

if __name__ == "__main__":
    unittest.main()
