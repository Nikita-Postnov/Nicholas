import ast
import unittest
from pathlib import Path

TREE = ast.parse((Path(__file__).resolve().parent / "Nicholas.py").read_text(encoding="utf-8"))
DIALOG = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "NicholasDiagnosticsDialog")


class DiagnosticsTests(unittest.TestCase):
    def test_ondemand_checks_and_threading(self):
        names = {node.name for node in DIALOG.body if isinstance(node, ast.FunctionDef)}
        self.assertTrue({"check_network", "check_microphone", "_start_probe", "_finish_probe"} <= names)
        source = ast.unparse(DIALOG)
        self.assertIn("threading.Thread", source)
        self.assertIn("probe_result.emit", source)
        self.assertIn("probe_result.connect", source)
        self.assertIn("Проверить NPCore", source)
        self.assertIn("Проверить микрофон", source)
        self.assertIn("probe_nicholas_microphone_capture", source)
        self.assertIn("timeout=7", source)
        self.assertIn("deque(maxlen=12)", source)
        self.assertIn("История проверок текущего окна", source)
        self.assertIn("_probe_history.append", source)

    def test_voice_settings_and_retry_failures_are_visible(self):
        function = next(node for node in TREE.body if isinstance(node, ast.FunctionDef)
                        and node.name == "nicholas_diagnostic_lines")
        source = ast.unparse(function)
        self.assertIn("Чувствительность микрофона", source)
        self.assertIn("Ошибок микрофона подряд", source)
        self.assertIn("mic_sensitivity", source)

    def test_no_background_capture_or_sensitive_output(self):
        source = ast.unparse(DIALOG)
        self.assertNotIn("waveInOpen", source)
        self.assertNotIn("token[", source)
        self.assertNotIn("response.items()", source)
        self.assertNotIn("subprocess.Popen", source)


if __name__ == "__main__":
    unittest.main()
