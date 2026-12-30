"""Повторное wake-слово Ник не теряет команду и не снижает порог одиночного обращения."""
import ast
import math
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
NAMES = {"contains_nicholas_wake", "nicholas_repeated_nick_verified",
         "verified_nicholas_wake", "remaining_nicholas_command",
         "nicholas_partial_command_ready"}
parts = [node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name in NAMES]
assert len(parts) == len(NAMES)
NS = {"math": math, "re": re}
exec(compile(ast.Module(body=parts, type_ignores=[]), "Nicholas.py", "exec"), NS)


def words(first=0.91, second=0.92, action=0.94):
    return [
        {"word": "ник", "conf": first, "start": 0.0, "end": 0.29},
        {"word": "ник", "conf": second, "start": 0.34, "end": 0.64},
        {"word": "открой", "conf": action, "start": 0.78, "end": 1.23},
        {"word": "калькулятор", "conf": 0.97, "start": 1.3, "end": 2.0},
    ]


class RepeatedNickTests(unittest.TestCase):
    def test_double_wake_is_verified_and_command_extracted(self):
        phrase = "ник ник открой калькулятор"
        self.assertTrue(NS["verified_nicholas_wake"](phrase, words(), min_confidence=0.90))
        self.assertEqual(NS["remaining_nicholas_command"](phrase), "открой калькулятор")
        self.assertTrue(NS["nicholas_partial_command_ready"](phrase, words()))

    def test_wake_only_does_not_trigger(self):
        self.assertFalse(NS["verified_nicholas_wake"](
            "ник ник", words()[:2], min_confidence=0.90))
        self.assertEqual(NS["remaining_nicholas_command"]("ник ник"), "")

    def test_wrong_word_or_low_confidence_is_rejected(self):
        for data in (words(first=0.20), words(second=0.30),
                     words(action=0.20)):
            self.assertFalse(NS["verified_nicholas_wake"](
                "ник ник открой калькулятор", data, min_confidence=0.90))
        fake = words()
        fake[1]["word"] = "миг"
        self.assertFalse(NS["verified_nicholas_wake"](
            "ник ник открой калькулятор", fake, min_confidence=0.90))

    def test_repeated_nick_cannot_fallback_to_single_high_confidence_name(self):
        phrase = "Ник, Ник, открой калькулятор"
        for data in (words(first=0.99, second=0.20), words(first=0.99, action=0.89),
                     words(first=0.99, action=1.1), words(first=1.1),
                     words(first=0.99, action=float("nan"))):
            with self.subTest(data=data):
                self.assertFalse(NS["verified_nicholas_wake"](phrase, data))
        self.assertTrue(NS["verified_nicholas_wake"](phrase, words(first=0.99, action=0.90)))

    def test_single_nick_remains_strict(self):
        single = [{"word": "ник", "conf": 0.91, "start": 0, "end": 0.30},
                  {"word": "открой", "conf": 0.95, "start": 0.38, "end": 0.8}]
        self.assertFalse(NS["verified_nicholas_wake"](
            "ник открой", single, min_confidence=0.90))
        single[0]["conf"] = 0.98
        self.assertTrue(NS["verified_nicholas_wake"](
            "ник открой", single, min_confidence=0.90))

    def test_other_named_entities_do_not_trigger(self):
        self.assertFalse(NS["verified_nicholas_wake"](
            "миг миг открой калькулятор", words(), min_confidence=0.90))
        self.assertFalse(NS["verified_nicholas_wake"](
            "николай открой калькулятор", words(), min_confidence=0.90))

    def test_not_every_repetition_is_stripped(self):
        self.assertEqual(NS["remaining_nicholas_command"](
            "Николас, открой калькулятор"), "открой калькулятор")
        self.assertEqual(NS["remaining_nicholas_command"](
            "Ник, Ник, открой блокнот"), "открой блокнот")
        self.assertEqual(NS["remaining_nicholas_command"](
            "Ник, Никита, открой блокнот"), "Никита, открой блокнот")


if __name__ == "__main__":
    unittest.main()
