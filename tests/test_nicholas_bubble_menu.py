import ast
from pathlib import Path
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
HELPER = next(node for node in TREE.body
              if isinstance(node, ast.FunctionDef) and node.name == "bubble_position_outside_menu")
namespace = {}
exec(compile(ast.Module(body=[HELPER], type_ignores=[]), "<bubble-layout>", "exec"), namespace)
place = namespace["bubble_position_outside_menu"]


def rect(x, y, side, width, height, tail):
    if side == "down":
        return x, y, x + width + 2, y + height + tail + 2
    if side == "left":
        return x - tail, y, x + width + 2, y + height + 2
    return x, y, x + width + tail + 2, y + height + 2


def is_outside(box, other, gap=8):
    left, top, right, bottom = box
    ml, mt, mr, mb = other
    return right <= ml - gap or left >= mr + gap or bottom <= mt - gap or top >= mb + gap


class BubbleMenuTests(unittest.TestCase):
    def test_menu_on_right_moves_bubble_to_left(self):
        screen = (0, 0, 1200, 900)
        menu = (580, 150, 950, 885)
        out = place(485, 720, "down", 600, 780, 230, 66, 11, 1.0, screen, menu)
        self.assertIsNotNone(out)
        self.assertEqual(out[2], "right")
        box = rect(*out, 230, 66, 11)
        self.assertTrue(is_outside(box, menu))
        self.assertGreaterEqual(box[0], screen[0] + 4)

    def test_menu_on_left_moves_bubble_to_right(self):
        screen = (0, 0, 1200, 900)
        menu = (100, 150, 560, 885)
        out = place(510, 715, "down", 650, 780, 230, 66, 11, 1.0, screen, menu)
        self.assertIsNotNone(out)
        self.assertEqual(out[2], "left")
        self.assertTrue(is_outside(rect(*out, 230, 66, 11), menu))

    def test_keep_original_when_it_does_not_overlap_menu(self):
        screen = (0, 0, 1200, 900)
        menu = (750, 100, 1100, 885)
        original = (460, 600, "down")
        self.assertEqual(place(*original, 580, 760, 210, 70, 11, 1.0, screen, menu), original)

    def test_far_side_when_natural_position_is_not_clear(self):
        screen = (0, 0, 1500, 900)
        menu = (440, 50, 900, 850)
        out = place(400, 720, "down", 450, 780, 230, 66, 11, 1.0, screen, menu)
        self.assertIsNotNone(out)
        self.assertTrue(is_outside(rect(*out, 230, 66, 11), menu))

    def test_hide_when_no_unobstructed_space(self):
        self.assertIsNone(place(200, 600, "down", 300, 700, 230, 66, 11, 1.0,
                                (0, 0, 800, 900), (0, 0, 800, 900)))

    def test_context_menu_and_tray_are_used_for_avoidance(self):
        pet = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "Pet")
        methods = {n.name: n for n in pet.body if isinstance(n, ast.FunctionDef)}
        menu = ast.unparse(methods["window_menu"])
        bubble = ast.unparse(methods["_sync_bubble"])
        self.assertIn("self.active_menu = menu", menu)
        self.assertIn("self.active_menu = None", menu)
        self.assertIn("self.parent_app.tray_menu", bubble)
        self.assertIn("avoid_rect=avoid_rect", bubble)

    def test_bubble_hides_instead_of_covering_menu(self):
        bubble = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                      and node.name == "BubbleWin")
        method = next(n for n in bubble.body if isinstance(n, ast.FunctionDef) and n.name == "sync")
        code = ast.unparse(method)
        self.assertIn("bubble_position_outside_menu(", code)
        self.assertIn("if placement is None:", code)
        self.assertIn("self.hide()", code)


if __name__ == "__main__":
    unittest.main()
