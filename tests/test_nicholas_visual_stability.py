import ast
import copy
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def parse(path):
    return ast.parse(path.read_text(encoding="utf-8-sig"))


def method(tree, class_name, method_name):
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == class_name)
    return next(node for node in cls.body if isinstance(node, ast.FunctionDef) and node.name == method_name)


def function(tree, name):
    return next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == name)


def without_approved_wake_gesture(fn):
    cloned = copy.deepcopy(fn)
    removed = 0
    for item in ast.walk(cloned):
        if not isinstance(item, ast.If):
            continue
        test = item.test
        if not (isinstance(test, ast.Compare) and isinstance(test.left, ast.Name)
                and test.left.id == "a" and len(test.ops) == 1
                and isinstance(test.ops[0], ast.Eq)
                and len(test.comparators) == 1
                and isinstance(test.comparators[0], ast.Constant)
                and test.comparators[0].value == "wake_ack"):
            continue
        assert len(item.body) == 1
        call = item.body[0]
        assert isinstance(call, ast.Expr) and isinstance(call.value, ast.Call)
        assert isinstance(call.value.func, ast.Name)
        assert call.value.func.id == "nicholas_listening_pose"
        assert len(item.orelse) == 1 and isinstance(item.orelse[0], ast.If)
        successor = item.orelse[0]
        item.test, item.body, item.orelse = successor.test, successor.body, successor.orelse
        removed += 1
    assert removed == 1, "Должно быть только одно явно разрешённое изменение позы на имя"
    return cloned


class NicholasVisualBaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stable = parse(ROOT / "stable" / "Nicholas_STABLE_20261029.py")
        cls.current = parse(ROOT / "Nicholas.py")

    def test_transparency_painter_is_unchanged(self):
        self.assertEqual(
            ast.dump(function(self.stable, "paint_with_opacity"), include_attributes=False),
            ast.dump(function(self.current, "paint_with_opacity"), include_attributes=False),
        )

    def test_person_window_keeps_visual_invariants(self):
        stable_turn = method(self.stable, "Pet", "_turn_view")
        current_turn = method(self.current, "Pet", "_turn_view")
        self.assertEqual(
            ast.dump(stable_turn, include_attributes=False),
            ast.dump(current_turn, include_attributes=False),
        )
        init_code = ast.unparse(method(self.current, "Pet", "__init__"))
        self.assertIn("WA_TranslucentBackground", init_code)
        self.assertIn("setWindowTitle('Николас')", init_code)
        paint_code = ast.unparse(method(self.current, "Pet", "paintEvent"))
        self.assertIn("paint_with_opacity(self, self.opacity, draw)", paint_code)
        self.assertIn("draw_nicholas(p, pose)", paint_code)
        pose_code = ast.unparse(method(self.current, "Pet", "build_pose"))
        self.assertIn("nicholas_listening_pose(", pose_code)
        self.assertIn("self._finish_hands(", pose_code)

    def test_bubble_setup_and_paint_are_unchanged(self):
        baseline_init = method(self.stable, "BubbleWin", "__init__")
        current_init = method(self.current, "BubbleWin", "__init__")
        # Approved window-layer tracking and layout-cache fields are new. No other
        # change to the original visual initialization is allowed.
        expected_additions = {"self._last_layer_check_at = 0.0",
                              "self._layout_cache_key = None", "self._layout_cache_size = None"}
        additions = [node for node in current_init.body[1:]
                     if ast.unparse(node) in expected_additions]
        self.assertEqual({ast.unparse(node) for node in additions}, expected_additions)
        self.assertEqual(len(additions), len(expected_additions))
        self.assertEqual(
            ast.dump(ast.Module(body=baseline_init.body[1:], type_ignores=[]), include_attributes=False),
            ast.dump(ast.Module(body=[node for node in current_init.body[1:] if node not in additions],
                                type_ignores=[]), include_attributes=False),
        )
        window_flags = ast.unparse(current_init.body[0])
        for required in ("FramelessWindowHint", "Tool", "WindowDoesNotAcceptFocus",
                         "NoDropShadowWindowHint", "WindowStaysOnTopHint",
                         "always_on_top"):
            self.assertIn(required, window_flags)
        self.assertEqual(
            ast.dump(method(self.stable, "BubbleWin", "paintEvent"), include_attributes=False),
            ast.dump(method(self.current, "BubbleWin", "paintEvent"), include_attributes=False),
        )


if __name__ == "__main__":
    unittest.main()
