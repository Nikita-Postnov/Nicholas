import ast
import unittest
from pathlib import Path

TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig"))
DIALOG = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
METHOD = next(n for n in DIALOG.body if isinstance(n, ast.FunctionDef) and n.name == "_resolve_close_clarification")
SOURCE = ast.unparse(METHOD)

class CloseAsrCorrectionTests(unittest.TestCase):
    def test_correction_is_scoped_to_pending_close(self):
        self.assertLess(SOURCE.index("if not deadline"), SOURCE.index('"кикулятор"'))
        self.assertIn('"кикулятор": "калькулятор"', SOURCE)
        self.assertIn("corrected in WINDOW_NAME_ALIASES", SOURCE)

    def test_unknown_target_is_clarified_not_sent_to_chat(self):
        self.assertIn("Не расслышал название приложения", SOURCE)
        self.assertIn("self._close_clarification_until = time.monotonic() + 20.0", SOURCE)
        self.assertTrue(SOURCE.rstrip().endswith("return True"))

if __name__ == "__main__":
    unittest.main()
