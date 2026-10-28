import ast
import math
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "turn_body_width")
ns = {"math": math}
exec(compile(ast.Module(body=[fn], type_ignores=[]), "Nicholas.py", "exec"), ns)


class TurnVolumeTests(unittest.TestCase):
    def test_turn_never_flattens_character(self):
        widths = [ns["turn_body_width"](i / 100) for i in range(101)]
        self.assertGreaterEqual(min(widths), 0.84 - 1e-9)
        self.assertLessEqual(max(widths), 1.0 + 1e-9)

    def test_symmetric_and_continuous(self):
        width = ns["turn_body_width"]
        self.assertAlmostEqual(width(0), 1.0)
        self.assertAlmostEqual(width(1), 1.0)
        self.assertAlmostEqual(width(0.5), 0.84)
        for i in range(51):
            self.assertAlmostEqual(width(i / 100), width(1 - i / 100))
        self.assertAlmostEqual(width(-1), 1.0)
        self.assertAlmostEqual(width(2), 1.0)

    def test_both_halves_use_same_width_function(self):
        pet = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Pet")
        method = next(n for n in pet.body if isinstance(n, ast.FunctionDef)
                      and n.name == "_turn_view")
        source = ast.unparse(method)
        self.assertIn("squeeze=turn_body_width(k)", source)
        self.assertIn("pose.squeeze = turn_body_width(k)", source)


if __name__ == "__main__":
    unittest.main()
