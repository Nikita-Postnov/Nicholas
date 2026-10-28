import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
pet = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Pet")
methods = [n for n in pet.body if isinstance(n, ast.FunctionDef)]
pose_methods = [n for n in methods if all(
    text in ast.unparse(n) for text in ('"wake_ack"', '"high_five"', '"high_five_offer"'))]


class GesturePolishTests(unittest.TestCase):
    def test_gestures_keep_laptop_supported(self):
        self.assertTrue(pose_methods)
        source = ast.unparse(pose_methods[0])
        for name in ("wake_ack", "high_five_offer", "high_five"):
            node = next(
                n for n in ast.walk(pose_methods[0])
                if isinstance(n, ast.Compare)
                and any(isinstance(v, ast.Constant) and v.value == name for v in ast.walk(n))
            )
            self.assertIsNotNone(node)
        self.assertGreaterEqual(source.count("pose.laptop = 'open'"), 3)
        self.assertGreaterEqual(source.count("pose.grip = (True, False)"), 3)

    def test_high_five_has_smooth_exit(self):
        source = ast.unparse(pose_methods[0])
        self.assertIn("self.act_dur - t", source)
        self.assertIn("release", source)


if __name__ == "__main__":
    unittest.main()
