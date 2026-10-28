import ast
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
tree = ast.parse(source)

class PortablePiperVoiceTests(unittest.TestCase):
    def test_voice_assets_are_portable_and_explicit(self):
        assets = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "nicholas_piper_assets")
        text = ast.unparse(assets)
        self.assertIn("SCRIPT_PATH.parent", text)
        self.assertIn("ru_RU-dmitri-medium.onnx", text)
        self.assertIn("piper.exe", text)
        self.assertIn("config", text)
        self.assertIn("return None", text)

    def test_neural_synthesis_is_child_process_and_fallback_remains(self):
        speech = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasSpeech")
        text = ast.unparse(speech)
        self.assertIn("nicholas_piper_assets()", text)
        self.assertIn("PlaySync()", text)
        self.assertIn("Remove-Item", text)
        self.assertIn("System.Speech", text)
        self.assertIn("subprocess.Popen", text)
        self.assertIn("shell=False", text)

if __name__ == "__main__":
    unittest.main()
