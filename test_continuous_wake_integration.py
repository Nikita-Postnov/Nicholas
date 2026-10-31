import ast
import unittest
from pathlib import Path


MODULE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
WAKE = next(node for node in MODULE.body if isinstance(node, ast.ClassDef) and node.name == "NicholasWakeListener")


class ContinuousWakeIntegrationTests(unittest.TestCase):
    def test_no_implicit_followup_session_without_wake_name(self):
        init = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")
        listen = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "_listen")
        self.assertNotIn("followup_deadline", ast.unparse(init))
        self.assertNotIn("followup_deadline", ast.unparse(listen))

    def test_each_command_requires_explicit_name(self):
        listen = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "_listen")
        source = ast.unparse(listen)
        self.assertIn("heard_name = verified_nicholas_wake(phrase, words, min_confidence=final_minimum)", source)
        self.assertIn("if not heard_name:", source)
        self.assertLess(source.index("if not heard_name:"), source.index("self.detected.emit(command_audio, phrase)"))

    def test_single_capture_is_rearmed_after_detection(self):
        listen = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "_listen")
        source = ast.unparse(listen)
        self.assertIn("stop.set()", source)
        self.assertIn("self.detected.emit(command_audio, phrase)", source)


if __name__ == "__main__":
    unittest.main()
