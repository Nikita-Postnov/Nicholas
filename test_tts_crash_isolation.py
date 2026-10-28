import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
speech = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasSpeech")
source = ast.unparse(speech)

class SpeechCrashIsolationTests(unittest.TestCase):
    def test_no_native_qt_engine_in_main_process(self):
        self.assertNotIn("QTextToSpeech(", source)
        self.assertIn("subprocess.Popen(", source)
        self.assertIn("creationflags=CREATE_NO_WINDOW", source)

    def test_untrusted_speech_is_encoded_not_interpreted_as_script(self):
        self.assertIn("base64.b64encode(spoken.encode('utf-8'))", source)
        self.assertIn("FromBase64String", source)
        self.assertIn("shell=False", source)

    def test_stop_and_completion_resume_voice(self):
        self.assertIn("process.terminate()", source)
        self.assertIn("wake.resume()", source)
        self.assertIn("chat._resume_voice()", source)

if __name__ == "__main__":
    unittest.main()
