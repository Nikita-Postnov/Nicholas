import ast
import math
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
NAMES = (
    "nicholas_speech_endpoint",
    "nicholas_voice_threshold",
    "contains_nicholas_wake",
    "remaining_nicholas_command",
)


def load_voice_helpers():
    tree = ast.parse((ROOT / "Nicholas.py").read_text(encoding="utf-8-sig"))
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in NAMES
    ]
    if {node.name for node in functions} != set(NAMES):
        raise AssertionError("Не найдены ожидаемые функции голосового управления")
    module = ast.Module(body=functions, type_ignores=[])
    namespace = {"math": math, "re": re}
    exec(compile(ast.fix_missing_locations(module), str(ROOT / "Nicholas.py"), "exec"), namespace)
    return namespace


class NicholasVoiceHelperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_voice_helpers()

    def test_wake_word_requires_a_whole_word(self):
        wake = self.helpers["contains_nicholas_wake"]
        self.assertTrue(wake("Николас, открой калькулятор"))
        self.assertFalse(wake("Привет, НИКОЛАС!"))
        self.assertTrue(wake("Эй, НИКОЛАС!"))
        self.assertFalse(wake("николасов"))
        self.assertFalse(wake("не зови николасика"))
        self.assertFalse(wake(None))

    def test_command_contains_only_text_after_wake(self):
        command = self.helpers["remaining_nicholas_command"]
        self.assertEqual(command("Николас, открой калькулятор"), "открой калькулятор")
        self.assertEqual(command("Эй, Николас — сверни окно"), "сверни окно")
        self.assertEqual(command("Николас!"), "")
        self.assertEqual(command("открой калькулятор"), "")
        self.assertEqual(command(None), "")

    def test_speech_endpoint_requires_speech_then_silence(self):
        endpoint = self.helpers["nicholas_speech_endpoint"]
        self.assertFalse(endpoint(0.0, None, 5.0))
        self.assertFalse(endpoint(0.0, 0.5, 0.8))
        self.assertFalse(endpoint(0.0, 1.0, 1.4))
        self.assertTrue(endpoint(0.0, 1.0, 1.7))
        self.assertTrue(endpoint(0.0, 1.0, 2.0))

    def test_sensitivity_order_and_bounds(self):
        threshold = self.helpers["nicholas_voice_threshold"]
        self.assertLess(threshold(100.0, "maximum"), threshold(100.0, "high"))
        self.assertLess(threshold(100.0, "high"), threshold(100.0, "normal"))
        self.assertLess(threshold(100.0, "normal"), threshold(100.0, "low"))
        minimums = {"maximum": 45.0, "high": 75.0, "normal": 115.0, "low": 300.0}
        for noise in (0.0, 100.0, 500.0, 10000.0):
            for sensitivity in (*minimums, "invalid"):
                with self.subTest(noise=noise, sensitivity=sensitivity):
                    lower = minimums.get(sensitivity, minimums["normal"])
                    self.assertGreaterEqual(threshold(noise, sensitivity), lower)
                    self.assertLessEqual(threshold(noise, sensitivity), 2000.0)
        self.assertEqual(threshold(100.0, "invalid"), threshold(100.0, "normal"))


if __name__ == "__main__":
    unittest.main()
