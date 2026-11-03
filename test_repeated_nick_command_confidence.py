import ast
import math
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().with_name("Nicholas.py")
FUNCTIONS = (
    "contains_nicholas_wake",
    "remaining_nicholas_command",
    "nicholas_repeated_nick_verified",
    "verified_nicholas_wake",
)


def load_wake_functions():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    selected = [node for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS]
    if len(selected) != len(FUNCTIONS):
        raise AssertionError("Не найдены функции распознавания обращения")
    namespace = {"math": math, "re": re}
    module = ast.Module(body=selected, type_ignores=[])
    exec(compile(ast.fix_missing_locations(module), str(SOURCE), "exec"), namespace)
    return namespace


class RepeatedNickConfidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wake = load_wake_functions()

    @staticmethod
    def words(*values):
        start = 0.0
        result = []
        for word, confidence in values:
            result.append({"word": word, "conf": confidence,
                           "start": start, "end": start + 0.24})
            start += 0.33
        return result

    def test_low_confidence_command_is_allowed_after_two_clear_names(self):
        phrase = "ник ник найди про питона"
        words = self.words(("ник", 0.96), ("ник", 0.94), ("найди", 0.44),
                           ("про", 0.55), ("питона", 0.67))
        self.assertTrue(self.wake["verified_nicholas_wake"](phrase, words))
        self.assertEqual(self.wake["remaining_nicholas_command"](phrase), "найди про питона")

    def test_low_confidence_second_name_is_rejected(self):
        phrase = "ник ник найди про питона"
        words = self.words(("ник", 0.95), ("ник", 0.61), ("найди", 0.99))
        self.assertFalse(self.wake["verified_nicholas_wake"](phrase, words))

    def test_incorrect_first_action_is_rejected(self):
        phrase = "ник ник найди про питона"
        words = self.words(("ник", 0.96), ("ник", 0.95), ("открой", 0.98))
        self.assertFalse(self.wake["verified_nicholas_wake"](phrase, words))

    def test_long_gap_between_names_is_rejected(self):
        words = self.words(("ник", 0.99), ("ник", 0.99), ("найди", 0.60))
        words[1]["start"] = 2.2
        words[1]["end"] = 2.44
        words[2]["start"] = 2.53
        words[2]["end"] = 2.77
        self.assertFalse(self.wake["verified_nicholas_wake"](
            "ник ник найди про питона", words))

    def test_single_nick_keeps_high_confidence_threshold(self):
        phrase = "ник найди про питона"
        self.assertFalse(self.wake["verified_nicholas_wake"](
            phrase, self.words(("ник", 0.94), ("найди", 0.55))))
        self.assertTrue(self.wake["verified_nicholas_wake"](
            phrase, self.words(("ник", 0.97), ("найди", 0.55))))


if __name__ == "__main__":
    unittest.main()
