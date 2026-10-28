import ast
import ntpath
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
wanted = {"PROGRAM_VOICE_ALIASES", "KNOWN_APP_NAMES"}
nodes = []
for node in tree.body:
    if isinstance(node, ast.Assign) and any(isinstance(x, ast.Name) and x.id in wanted for x in node.targets):
        nodes.append(node)
    if isinstance(node, ast.FunctionDef) and node.name in (
        "normalized_program_voice_name", "normalize_allowed_programs",
        "allowed_program_for_phrase", "requested_program_target",
        "program_phrase_needs_configuration",
    ):
        nodes.append(node)
ns = {"re": re, "ntpath": ntpath}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "program_alias", "exec"), ns)


class ApprovedProgramVoiceAliasesTests(unittest.TestCase):
    def test_russian_chrome_matches_approved_exe_alias(self):
        allowed = [{"name": "Google Chrome", "path": "C:\\Apps\\chrome.exe"}]
        for command in ("Николас, открой гугл хром", "открой Google", "Николас, открой гугл", "открой хром",
                        "открыть Chrome", "запусти Google Chrome"):
            result = ns["allowed_program_for_phrase"](command, allowed)
            self.assertIsNotNone(result, command)
            self.assertEqual(result["path"], "C:\\Apps\\chrome.exe")

    def test_other_approved_app_works_with_spoken_name(self):
        allowed = [{"name": "Telegram", "path": "C:\\Apps\\telegram.exe"}]
        self.assertIsNotNone(ns["allowed_program_for_phrase"]("открой телеграм", allowed))

    def test_nonapproved_app_is_not_launched(self):
        allowed = [{"name": "Telegram", "path": "C:\\Apps\\telegram.exe"}]
        self.assertIsNone(ns["allowed_program_for_phrase"]("открой гугл хром", allowed))
        self.assertTrue(ns["program_phrase_needs_configuration"]("открой гугл хром", allowed))

    def test_unknown_and_compound_commands_are_rejected(self):
        allowed = [{"name": "Google Chrome", "path": "C:\\Apps\\chrome.exe"}]
        self.assertIsNone(ns["allowed_program_for_phrase"]("не открывай хром", allowed))
        self.assertIsNone(ns["allowed_program_for_phrase"]("открой хром и блокнот", allowed))


if __name__ == "__main__":
    unittest.main()
