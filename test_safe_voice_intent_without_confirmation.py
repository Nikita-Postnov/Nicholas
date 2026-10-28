import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
dialog = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
method = next(n for n in dialog.body if isinstance(n, ast.FunctionDef) and n.name == "_handle_pc_command")


class SafeVoiceIntentTests(unittest.TestCase):
    def test_safe_app_intent_never_adds_confirmation(self):
        source = ast.unparse(method)
        self.assertIn('action not in (\'calculator\', \'notepad\', \'explorer\', \'taskmgr\')', source)
        self.assertIn("question = WINDOWS_PC_CONFIRM.get(action)", source)
        self.assertIn("execute_windows_pc_command(action)", source)

    def test_other_free_speech_intents_still_require_confirmation(self):
        source = ast.unparse(method)
        self.assertIn("if action_override is not None and action not in", source)
        self.assertIn("russian_question(", source)


if __name__ == "__main__":
    unittest.main()
