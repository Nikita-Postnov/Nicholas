import ast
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

    def test_person_window_setup_and_paint_are_unchanged(self):
        for name in ("__init__", "paintEvent", "build_pose", "_turn_view"):
            with self.subTest(method=name):
                self.assertEqual(
                    ast.dump(method(self.stable, "Pet", name), include_attributes=False),
                    ast.dump(method(self.current, "Pet", name), include_attributes=False),
                )

    def test_bubble_setup_and_paint_are_unchanged(self):
        for name in ("__init__", "paintEvent"):
            with self.subTest(method=name):
                self.assertEqual(
                    ast.dump(method(self.stable, "BubbleWin", name), include_attributes=False),
                    ast.dump(method(self.current, "BubbleWin", name), include_attributes=False),
                )


if __name__ == "__main__":
    unittest.main()
