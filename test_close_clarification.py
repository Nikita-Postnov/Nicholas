import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig"))
dialog = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")

def source(name):
    return ast.unparse(next(n for n in dialog.body if isinstance(n, ast.FunctionDef) and n.name == name))

class CloseClarificationTests(unittest.TestCase):
    def test_bare_close_starts_clarification_instead_of_npcore(self):
        method = source("_resolve_close_clarification")
        self.assertIn("'закройте'", method)
        self.assertIn("Что именно закрыть?", method)
        self.assertIn("time.monotonic() + 20.0", method)

    def test_followup_uses_whitelisted_window_names(self):
        method = source("_resolve_close_clarification")
        self.assertIn("corrected in WINDOW_NAME_ALIASES", method)
        self.assertIn("execute_named_window_action", method)
        self.assertIn("'window_close'", method)

    def test_both_voice_and_text_route_before_generic_chat(self):
        self.assertLess(source("voice_result").index("_resolve_close_clarification"),
                        source("voice_result").index("_handle_pc_command"))
        self.assertLess(source("submit").index("_resolve_close_clarification"),
                        source("submit").index("_handle_pc_command"))

if __name__ == "__main__":
    unittest.main()
