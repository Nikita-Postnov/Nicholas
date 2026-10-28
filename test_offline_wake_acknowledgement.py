import ast
import unittest
from pathlib import Path

TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
LISTENER = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasWakeListener")
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")


def method(owner, name):
    return ast.unparse(next(n for n in owner.body
                            if isinstance(n, ast.FunctionDef) and n.name == name))


class OfflineWakeAcknowledgementTests(unittest.TestCase):
    def test_local_wake_does_not_require_npcore_connection(self):
        refresh = method(LISTENER, "refresh")
        self.assertNotIn("not self.app.rem.connected", refresh)
        self.assertIn("wake_assets_present()", refresh)
        self.assertIn("self.worker.is_alive()", refresh)

    def test_detection_always_shows_local_acknowledgement(self):
        handler = method(APP, "_on_wake_detected")
        self.assertIn("self.open_npcore_chat()", handler)
        self.assertIn("Слышу тебя", handler)
        self.assertIn("NPCore сейчас не подключён", handler)
        self.assertIn("не смог выделить команду", handler)
        self.assertIn("self.companion.voice(wav)", handler)


if __name__ == "__main__":
    unittest.main()
