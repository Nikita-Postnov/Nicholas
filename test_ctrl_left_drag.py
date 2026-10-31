import ast
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
tree = ast.parse(source)
pet = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Pet")
def method(name):
    return ast.unparse(next(n for n in pet.body if isinstance(n, ast.FunctionDef) and n.name == name))

class CtrlLeftDragTests(unittest.TestCase):
    def test_ctrl_left_uses_win32_key_polling(self):
        source = method("_poll_ctrl_drag")
        self.assertIn("GetAsyncKeyState(1)", source)
        self.assertIn("GetAsyncKeyState(17)", source)
        self.assertIn("not self._ctrl_drag_left_down", source)

    def test_drag_begins_only_over_character(self):
        self.assertIn("self._hover_body()", method("_poll_ctrl_drag"))

    def test_cursor_offset_is_preserved_and_release_restores_fall(self):
        source = method("_poll_ctrl_drag")
        self.assertIn("self.px - cur.x()", source)
        self.assertIn("self.py - cur.y()", source)
        self.assertIn("self.start('fall', 1000000000.0)", source)

    def test_frame_polls_before_physics(self):
        source = method("_frame")
        self.assertLess(source.index("self._poll_ctrl_drag()"), source.index("if self.dragging:"))

    def test_window_remains_clickthrough(self):
        source = method("__init__")
        self.assertIn("WindowTransparentForInput", source)
        self.assertIn("WA_TransparentForMouseEvents", source)

if __name__ == "__main__":
    unittest.main()
