import ast
import ntpath
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
wanted = {"normalize_allowed_programs", "allowed_program_for_phrase"}
nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
ns = {"ntpath": ntpath, "re": re}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "Nicholas.py", "exec"), ns)


class ProgramSynonymTests(unittest.TestCase):
    def test_synonym_launch_matches_only_approved_exe(self):
        approved = [{"name": "Google Chrome", "path": "C:\\Apps\\chrome.exe",
                     "aliases": ["браузер", "мой браузер"]}]
        for phrase in ("Николас, открой браузер", "запусти мой браузер"):
            self.assertEqual(ns["allowed_program_for_phrase"](phrase, approved)["path"],
                             "C:\\Apps\\chrome.exe")
        self.assertIsNone(ns["allowed_program_for_phrase"]("открой телеграм", approved))

    def test_unsafe_program_is_not_authorized_through_alias(self):
        entries = [{"name": "Shell", "path": "C:\\Windows\\System32\\cmd.exe",
                    "aliases": ["моя оболочка"]}]
        self.assertEqual(ns["normalize_allowed_programs"](entries), [])
        self.assertIsNone(ns["allowed_program_for_phrase"]("открой моя оболочка", entries))

    def test_aliases_are_bounded_and_existing_entries_remain_compatible(self):
        old = [{"name": "Telegram", "path": "C:\\Apps\\telegram.exe"}]
        self.assertEqual(ns["normalize_allowed_programs"](old), old)
        updated = old[0] | {"aliases": ["  МОЙ ЧАТ  ", "мой чат", "нормальная команда", "!"]}
        self.assertEqual(ns["normalize_allowed_programs"]([updated])[0]["aliases"],
                         ["мой чат", "нормальная команда"])

    def test_dialog_has_editing_entrypoint(self):
        dialog = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                      and n.name == "NicholasAllowedProgramsDialog")
        methods = {n.name: ast.unparse(n) for n in dialog.body
                   if isinstance(n, ast.FunctionDef)}
        self.assertIn("edit_aliases", methods)
        self.assertIn('self.app._set(\'allowed_programs\', entries)', methods["edit_aliases"])


if __name__ == "__main__":
    unittest.main()
