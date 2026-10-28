import ast
import unittest
from pathlib import Path

TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))


def node(name):
    return next(item for item in TREE.body if getattr(item, "name", None) == name)


class WakeTelemetryTests(unittest.TestCase):
    def test_wake_listener_reports_counts_not_transcripts(self):
        listener = node("NicholasWakeListener")
        source = ast.unparse(listener)
        self.assertIn("observed.emit(heard_name)", source)
        self.assertIn("self.capture_count += 1", source)
        self.assertIn("self.wake_count += 1", source)
        self.assertNotIn("self.observed.emit(phrase)", source)

    def test_diagnostics_provides_session_counters(self):
        source = ast.unparse(node("nicholas_diagnostic_lines"))
        self.assertIn("Завершённых записей в этом сеансе", source)
        self.assertIn("Распознанных обращений в этом сеансе", source)
        self.assertIn("Последнее распознанное обращение", source)


if __name__ == "__main__":
    unittest.main()
