import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
dialog = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
method = next(n for n in dialog.body if isinstance(n, ast.FunctionDef) and n.name == "_handle_pc_command")
source = ast.unparse(method)

class SafeVoiceIntentTests(unittest.TestCase):
    def test_explicit_infinitive_calculator_command_has_no_model_confirmation(self):
        self.assertIn("'открыть калькулятор'", source)
        self.assertIn("'включить калькулятор'", source)
        self.assertIn("action == 'calculator'", source)
        self.assertIn("execute_windows_pc_command(action)", source)

    def test_unrelated_model_intent_preserves_confirmation(self):
        self.assertIn("if action_override is not None and not", source)
        self.assertIn("russian_question(", source)
        self.assertIn("question = WINDOWS_PC_CONFIRM.get(action)", source)

if __name__ == "__main__":
    unittest.main()
