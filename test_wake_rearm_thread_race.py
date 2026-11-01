import ast
import unittest
from pathlib import Path


source = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
wake = next(node for node in source.body if isinstance(node, ast.ClassDef) and node.name == "NicholasWakeListener")


class WakeRearmThreadRaceTests(unittest.TestCase):
    def test_running_old_thread_schedules_another_attempt(self):
        refresh = next(node for node in wake.body if isinstance(node, ast.FunctionDef) and node.name == "refresh")
        text = ast.unparse(refresh)
        self.assertIn("self.worker.is_alive()", text)
        self.assertIn("QTimer.singleShot(100, self.refresh)", text)
        self.assertLess(text.index("QTimer.singleShot(100, self.refresh)"), text.index("self.stop_event = threading.Event()"))


if __name__ == "__main__":
    unittest.main()
