import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
chat = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
handler = next(n for n in chat.body if isinstance(n, ast.FunctionDef) and n.name == "_handle_pc_command")
src = ast.unparse(handler)


class WakeRearmAfterVoiceActionTests(unittest.TestCase):
    def test_successful_safe_voice_launch_hides_chat(self):
        self.assertIn("completed and is_voice and action in", src)
        self.assertIn("'calculator'", src)
        self.assertIn("QTimer.singleShot(0, self.hide)", src)

    def test_manual_and_destructive_actions_keep_normal_behavior(self):
        self.assertIn("elif not completed or action not in", src)
        self.assertIn("self._resume_voice()", src)
        self.assertNotIn("'shutdown', 'restart', 'lock', 'sleep', 'calculator'", src)


if __name__ == "__main__":
    unittest.main()
