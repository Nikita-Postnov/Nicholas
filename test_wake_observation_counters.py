import ast
import unittest
from pathlib import Path

TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))


def get_node(name):
    return next(item for item in TREE.body if getattr(item, "name", None) == name)


class WakeObservationTests(unittest.TestCase):
    def test_recording_counts_do_not_keep_speech(self):
        source = ast.unparse(get_node("NicholasWakeListener"))
        self.assertIn("self.observed.emit(heard_name)", source)
        self.assertIn("self.capture_count += 1", source)
        self.assertIn("self.wake_count += 1", source)
        self.assertNotIn("self.observed.emit(phrase)", source)

    def test_diagnostic_lines_expose_live_counts(self):
        source = ast.unparse(get_node("nicholas_diagnostic_lines"))
        self.assertIn("Речевых записей в сеансе", source)
        self.assertIn("Распознано обращений", source)


if __name__ == "__main__":
    unittest.main()
