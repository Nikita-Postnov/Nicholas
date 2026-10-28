import ast
import unittest
from pathlib import Path


MODULE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
WAKE = next(node for node in MODULE.body if isinstance(node, ast.ClassDef) and node.name == "NicholasWakeListener")


class ContinuousWakeIntegrationTests(unittest.TestCase):
    def test_followup_deadline_is_initialized(self):
        init = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "__init__")
        self.assertIn("self.followup_deadline = 0.0", ast.unparse(init))

    def test_followup_does_not_require_repeating_wake_word(self):
        listen = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "_listen")
        source = ast.unparse(listen)
        self.assertIn("now < self.followup_deadline", source)
        self.assertIn("self.followup_deadline = now + 12.0", source)
        self.assertIn("heard_name or followup", source)
        self.assertIn("self.detected.emit(command_audio, phrase)", source)

    def test_explicit_exit_is_checked_before_new_wake_detection(self):
        listen = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "_listen")
        source = ast.unparse(listen)
        self.assertLess(source.index("exit_phrase in"), source.index("heard_name = contains_nicholas_wake(phrase)"))
        self.assertIn("now < self.followup_deadline", source)

    def test_followup_uses_full_audio_and_still_supports_exit(self):
        listen = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef) and node.name == "_listen")
        source = ast.unparse(listen)
        self.assertIn("exit_phrase in", source)
        self.assertIn("command_audio = wav", source)
        self.assertIn("trim_nicholas_wake_audio(wav, words)", source)


if __name__ == "__main__":
    unittest.main()
