import ast
import unittest
from pathlib import Path

TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig"))

def method(owner, name):
    cls = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == owner)
    return ast.unparse(next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name))

class WakeDialogVisibilityTests(unittest.TestCase):
    def test_confirmed_wake_opens_dialog_before_local_command(self):
        source = method("NicholasApp", "_on_wake_detected")
        self.assertLess(source.index("self.open_npcore_chat()"), source.index("parse_windows_pc_command(command"))
        self.assertIn("self._npcore_chat._wake_visible_session = True", source)

    def test_voice_actions_do_not_hide_wake_dialog(self):
        self.assertIn("not self._wake_visible_session", method("NPCoreChatDialog", "_handle_pc_command"))
        self.assertIn("not getattr(dialog, '_wake_visible_session', False)",
                      method("NicholasApp", "run_allowed_program_command"))
        self.assertIn("not self._wake_visible_session", method("NPCoreChatDialog", "_handle_pc_command"))

    def test_npcore_disconnect_does_not_hide_dialog(self):
        source = method("NicholasApp", "_on_wake_detected")
        self.assertNotIn("dlg.hide()", source)

if __name__ == "__main__":
    unittest.main()
