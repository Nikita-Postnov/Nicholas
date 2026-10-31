import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig"))
speech = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasSpeech")
dialog = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")

def method(cls, name):
    return ast.unparse(next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == name))

class TtsHandoffTests(unittest.TestCase):
    def test_tts_release_sets_cooldown(self):
        source = method(speech, "_release")
        self.assertIn("time.monotonic() + 0.6", source)
        self.assertIn("_conversation_until", source)

    def test_microphone_waits_for_tts(self):
        source = method(dialog, "_start_voice")
        self.assertIn("talker", source)
        self.assertIn("_tts_resume_after", source)

    def test_continuous_session_resumes_after_cooldown(self):
        source = method(dialog, "_conversation_tick")
        self.assertIn("not getattr(talker, 'active', False)", source)
        self.assertIn("time.monotonic() >= self._tts_resume_after", source)
        self.assertIn("QTimer.singleShot(350", source)

if __name__ == "__main__":
    unittest.main()
