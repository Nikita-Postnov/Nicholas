import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))

def endpoint():
    node = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "nicholas_speech_endpoint")
    ns = {}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), ns)
    return ns["nicholas_speech_endpoint"]

class SilenceEndpointTests(unittest.TestCase):
    def test_speech_ends_after_half_second_of_silence(self):
        done = endpoint()
        self.assertFalse(done(0.0, 0.7, 1.19))
        self.assertTrue(done(0.0, 0.7, 1.21))

    def test_does_not_stop_before_speech_or_on_short_pause(self):
        done = endpoint()
        self.assertFalse(done(0.0, None, 9.0))
        self.assertFalse(done(0.0, 2.0, 2.4))
        self.assertFalse(done(0.0, 0.1, 0.8))

    def test_quick_mode_requires_confirmed_name_and_respects_pause(self):
        done = endpoint()
        self.assertFalse(done(0.0, 1.5, 1.85, quick=True))
        self.assertTrue(done(0.0, 1.5, 1.88, quick=True))
        self.assertFalse(done(0.0, 0.1, 0.55, quick=True))
        self.assertTrue(done(0.0, 0.1, 0.76, quick=True))
        self.assertFalse(done(0.0, 1.5, 1.88))

    def test_recorder_uses_silence_endpoint(self):
        node = next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "_nicholas_record_microphone")
        source = ast.unparse(node)
        self.assertIn("audio_seconds += len(samples) / (rate * 2)", source)
        self.assertIn("last_speech = audio_seconds", source)
        self.assertIn("nicholas_speech_endpoint(0.0, last_speech, audio_seconds, quick=fast_wake)", source)
        self.assertNotIn("last_speech = time.monotonic()", source)

if __name__ == "__main__":
    unittest.main()
