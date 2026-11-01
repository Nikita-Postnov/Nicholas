import ast
import unittest
from pathlib import Path


tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
dialog = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
method = next(n for n in dialog.body if isinstance(n, ast.FunctionDef) and n.name == "_handle_pc_command")
source = ast.unparse(method)


def model_confirmation_guard():
    for node in ast.walk(method):
        if not isinstance(node, ast.If):
            continue
        test = node.test
        if not (isinstance(test, ast.BoolOp) and isinstance(test.op, ast.And)
                and len(test.values) == 2):
            continue
        override, exception = test.values
        if not (isinstance(override, ast.Compare)
                and isinstance(override.left, ast.Name)
                and override.left.id == "action_override"
                and len(override.ops) == 1
                and isinstance(override.ops[0], ast.IsNot)
                and len(override.comparators) == 1
                and isinstance(override.comparators[0], ast.Constant)
                and override.comparators[0].value is None
                and isinstance(exception, ast.UnaryOp)
                and isinstance(exception.op, ast.Not)):
            continue
        return node
    raise AssertionError("Не найдено условие подтверждения команды, распознанной ИИ")


def needs_model_confirmation(action, text, action_override):
    expression = ast.fix_missing_locations(ast.Expression(body=model_confirmation_guard().test))
    return eval(compile(expression, "<confirmation-test>", "eval"),
                {"__builtins__": {}},
                {"action": action, "text": text, "action_override": action_override})


class SafeVoiceIntentTests(unittest.TestCase):
    def test_explicit_infinitive_calculator_command_has_no_model_confirmation(self):
        self.assertIn("execute_windows_pc_command(action)", source)
        for phrase in ("открыть калькулятор", "включить калькулятор"):
            with self.subTest(phrase=phrase):
                self.assertFalse(needs_model_confirmation("calculator", phrase, "calculator"))

    def test_unrelated_model_intent_preserves_confirmation(self):
        self.assertIn("russian_question(", source)
        self.assertIn("question = WINDOWS_PC_CONFIRM.get(action)", source)
        for action, phrase in (
            ("calculator", "запусти вычисления"),
            ("notepad", "включить блокнот"),
            ("window_minimize", "сверни окно"),
            ("shutdown", "выключить компьютер"),
        ):
            with self.subTest(action=action, phrase=phrase):
                self.assertTrue(needs_model_confirmation(action, phrase, action))
        self.assertFalse(needs_model_confirmation("notepad", "включить блокнот", None))


if __name__ == "__main__":
    unittest.main()
