import ast
import ntpath
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
names = ("requested_program_target", "program_phrase_needs_configuration",
         "normalize_allowed_programs", "allowed_program_for_phrase")
nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
constant = next(node for node in tree.body if isinstance(node, ast.Assign) and any(
    isinstance(target, ast.Name) and target.id == "KNOWN_APP_NAMES" for target in node.targets))
ns = {"re": re, "ntpath": ntpath}
exec(compile(ast.Module(body=[constant] + nodes, type_ignores=[]), "programs", "exec"), ns)


class ProgramRoutingTests(unittest.TestCase):
    def test_registered_program_supports_one_phrase(self):
        entries = [{"name": "Google Chrome", "path": "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe"}]
        self.assertEqual(ns["allowed_program_for_phrase"]("Николас, открой Google Chrome", entries)["name"], "Google Chrome")
        self.assertEqual(ns["allowed_program_for_phrase"]("запустить программу Google Chrome", entries)["name"], "Google Chrome")
        self.assertFalse(ns["program_phrase_needs_configuration"]("Николас, открой Google Chrome", entries))

    def test_known_unconfigured_app_gets_local_guidance(self):
        self.assertTrue(ns["program_phrase_needs_configuration"]("Открой Google Chrome", []))
        self.assertTrue(ns["program_phrase_needs_configuration"]("Запусти программу Blender", []))

    def test_unrelated_queries_are_not_swallowed(self):
        for text in ("Открой заметку номер два", "Николас, не открывай Chrome",
                     "Открой Chrome и выключи компьютер", "Какие задачи на сегодня"):
            self.assertFalse(ns["program_phrase_needs_configuration"](text, []), text)


if __name__ == "__main__":
    unittest.main()
