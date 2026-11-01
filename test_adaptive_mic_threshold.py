import ast
import math
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
NODE = next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == "nicholas_voice_threshold")
namespace = {"math": math}
exec(compile(ast.Module(body=[NODE], type_ignores=[]), str(SOURCE), "exec"), namespace)
threshold = namespace["nicholas_voice_threshold"]


class AdaptiveMicrophoneThresholdTests(unittest.TestCase):
    def test_quiet_environment_keeps_minimum_threshold(self):
        self.assertEqual(threshold(0), 115.0)
        self.assertEqual(threshold(100), 240.0)
        self.assertEqual(threshold(0, "maximum"), 45.0)

    def test_background_noise_adapts_with_safe_ceiling(self):
        self.assertEqual(threshold(200), 480.0)
        self.assertEqual(threshold(1000), 2000.0)

    def test_presets_and_invalid_value_fallback(self):
        self.assertLess(threshold(200, "maximum"), threshold(200, "high"))
        self.assertLess(threshold(200, "high"), threshold(200, "normal"))
        self.assertGreater(threshold(200, "low"), threshold(200, "normal"))
        self.assertEqual(threshold(200, "unknown"), threshold(200, "normal"))

    def test_live_capture_uses_bounded_ambient_estimate(self):
        capture = next(node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name == "_nicholas_record_microphone")
        source = ast.unparse(capture)
        self.assertIn("threshold = nicholas_voice_threshold(noise_floor, sensitivity)", source)
        self.assertIn("noise_floor = 0.96 * noise_floor + 0.04 * power", source)
        self.assertIn("if power > threshold", source)


if __name__ == "__main__":
    unittest.main()
