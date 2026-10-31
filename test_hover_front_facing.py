import ast
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
tree = ast.parse(source)
pet = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "Pet")

def get_source(name):
    return ast.unparse(next(node for node in pet.body if isinstance(node, ast.FunctionDef) and node.name == name))

class HoverFrontFacingTests(unittest.TestCase):
    def test_hover_forces_front_pose(self):
        src = get_source("_build_pose")
        self.assertIn("self._hover_paused", src)
        self.assertIn("pose.side = False", src)
        self.assertIn("pose.look = (0.0, -0.1)", src)

    def test_facing_is_computed_before_transition(self):
        src = get_source("_build_pose")
        self.assertLess(src.index("pose.side = False"), src.index("self._turn_view(pose, now)"))

    def test_drag_and_airborne_not_overridden(self):
        src = get_source("_build_pose")
        self.assertIn("not self.dragging", src)
        self.assertIn("not self.airborne", src)

    def test_existing_clickthrough_and_drag_retained(self):
        self.assertIn("WindowTransparentForInput", get_source("__init__"))
        self.assertIn("self._poll_ctrl_drag()", get_source("_frame"))

if __name__ == "__main__":
    unittest.main()
