import ast
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
tree = ast.parse(source)
app = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "App") if any(isinstance(node, ast.ClassDef) and node.name == "App" for node in tree.body) else None

def find_toggle():
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == "_toggle_click_through":
            return ast.unparse(node)
    raise AssertionError("Missing toggle")

class ClickThroughToggleTests(unittest.TestCase):
    def test_saved_setting_and_checked_menu(self):
        self.assertIn('"click_through": True', source)
        self.assertIn('settings.addAction("Пропускать клики")', source)
        self.assertIn('click_through.setChecked(bool(st.get("click_through", True)))', source)

    def test_input_is_restored_after_repeated_toggles(self):
        code = find_toggle()
        self.assertIn('pet.hide()', code)
        self.assertIn('pet.setWindowFlags(flags)', code)
        self.assertIn('flags |= Qt.WindowType.WindowTransparentForInput', code)
        self.assertIn('pet.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, enabled)', code)
        self.assertLess(code.index('pet.hide()'), code.index('pet.setWindowFlags(flags)'))
        self.assertLess(code.index('pet.setWindowFlags(flags)'), code.index('pet.show()'))

    def test_does_not_change_ctrl_drag_implementation(self):
        self.assertIn('def _poll_ctrl_drag(self)', source)
        self.assertIn('GetAsyncKeyState(0x11)', source)

if __name__ == "__main__":
    unittest.main()
