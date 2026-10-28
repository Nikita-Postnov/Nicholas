import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
menu_filter = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "PersistentCheckMenuFilter")
app = next(n for n in tree.body if isinstance(n, ast.ClassDef)
           and n.name == "NicholasApp")


class PersistentMenuTests(unittest.TestCase):
    def test_only_checkable_actions_are_handled(self):
        method = next(n for n in menu_filter.body if isinstance(n, ast.FunctionDef)
                      and n.name == "eventFilter")
        code = ast.unparse(method)
        self.assertIn("action.isCheckable()", code)
        self.assertIn("action.isEnabled()", code)
        self.assertIn("action.menu() is None", code)
        self.assertIn("action.trigger()", code)

    def test_mouse_and_keyboard_are_supported(self):
        code = ast.unparse(menu_filter)
        self.assertIn("MouseButtonPress", code)
        self.assertIn("MouseButtonRelease", code)
        self.assertIn("self._pressed_menu", code)
        self.assertIn("self._pressed_action", code)
        self.assertIn("obj.setActiveAction(action)", code)
        self.assertIn("KeyPress", code)
        self.assertIn("Key_Return", code)
        self.assertIn("Key_Space", code)

    def test_filter_installed_recursively(self):
        code = ast.unparse(app)
        self.assertIn("self._install_persistent_menu_filter(m)", code)
        self.assertIn("menu.installEventFilter(self._persistent_menu_filter)", code)
        self.assertIn("visit(child)", code)


if __name__ == "__main__":
    unittest.main()
