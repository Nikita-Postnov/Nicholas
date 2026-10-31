import ast
import unittest
from pathlib import Path

src = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
tree = ast.parse(src)
pet = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Pet")
def method(name):
    return ast.unparse(next(n for n in pet.body if isinstance(n, ast.FunctionDef) and n.name == name))

class HoverClickthroughTests(unittest.TestCase):
    def test_pointer_is_transparent_to_character_window(self):
        init = method("__init__")
        self.assertIn("WindowTransparentForInput", init)
        self.assertIn("WA_TransparentForMouseEvents", init)

    def test_hover_detection_uses_cursor_position(self):
        hover = method("_hover_body")
        self.assertIn("cursor_pos()", hover)
        self.assertIn("self.px", hover)
        self.assertIn("self.py", hover)

    def test_hover_stops_walk_and_disables_cursor_chase(self):
        frame = method("_frame")
        self.assertIn("self._hover_paused = self._hover_body()", frame)
        self.assertIn("self.start('idle', 2.0)", frame)
        self.assertIn("if not self._hover_paused:", frame)

    def test_hover_prefers_front_gaze(self):
        face = method("_face")
        self.assertIn("if self._hover_paused:", face)
        self.assertIn("tgt = (0.0, -0.1)", face)

if __name__ == "__main__":
    unittest.main()
