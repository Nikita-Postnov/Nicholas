import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
handler = next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "_on_wake_detected")
source = ast.unparse(handler)

class DirectWakeLocalCommandsTests(unittest.TestCase):
    def test_safe_action_precedes_chat(self):
        self.assertLess(source.index("execute_windows_pc_command(action)"), source.index("self.open_npcore_chat()"))
        self.assertIn("action not in WINDOWS_PC_CONFIRM", source)
        self.assertIn("self.wake.resume()", source)

    def test_unsafe_action_still_uses_confirmation_flow(self):
        self.assertIn("self.open_npcore_chat()", source)
        self.assertIn("dlg._handle_pc_command(command, is_voice=True)", source)

if __name__ == "__main__":
    unittest.main()
