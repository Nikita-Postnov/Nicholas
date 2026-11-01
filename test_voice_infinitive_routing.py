import ast
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
TREE = ast.parse(SOURCE)


def function_node(name, owner=None):
    nodes = TREE.body
    if owner:
        nodes = next(node.body for node in TREE.body
                     if isinstance(node, ast.ClassDef) and node.name == owner)
    return next(node for node in nodes
                if isinstance(node, ast.FunctionDef) and node.name == name)


ns = {"re": re}
for name in ("requested_program_target", "unresolved_activation_target"):
    node = function_node(name)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "Nicholas.py", "exec"), ns)


class VoiceInfinitiveRoutingTests(unittest.TestCase):
    def test_imperative_and_infinitive_share_activation_target(self):
        target = ns["unresolved_activation_target"]
        for text in (
            "включи регулятор",
            "включить регулятор",
            "Николас, включить регулятор",
            "Николас, включи регулятор",
        ):
            with self.subTest(text=text):
                self.assertEqual(target(text), "регулятор")

    def test_questions_and_negations_are_not_commands(self):
        target = ns["unresolved_activation_target"]
        for text in ("как включить регулятор", "не включай регулятор",
                     "регулятор включить?", "открой калькулятор",
                     "сегодня я хочу включить регулятор", ""):
            with self.subTest(text=text):
                self.assertIsNone(target(text))

    def test_unresolved_activation_is_clarified_before_chat_fallback(self):
        src = ast.unparse(function_node("_handle_pc_command", "NPCoreChatDialog"))
        self.assertIn("unresolved_activation_target(text)", src)
        self.assertIn("Никакое действие пока не выполнено.", src)
        self.assertLess(src.index("run_allowed_program_command"),
                        src.index("unresolved_activation_target(text)"))
        self.assertLess(src.index("unresolved_activation_target(text)"),
                        src.index("return False"))

    def test_voice_uses_local_command_handler_before_remote_intent(self):
        src = ast.unparse(function_node("voice_result", "NPCoreChatDialog"))
        self.assertLess(src.index("self._handle_pc_command(text, is_voice=True)"),
                        src.index("looks_like_windows_intent(text)"))

    def test_no_unapproved_execution_or_command_substring_matching(self):
        src = ast.unparse(function_node("unresolved_activation_target"))
        self.assertIn("requested_program_target(text)", src)
        self.assertNotIn("subprocess", src)
        self.assertNotIn("eval(", src)


if __name__ == "__main__":
    unittest.main()
