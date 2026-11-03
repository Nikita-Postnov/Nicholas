"""Регрессия фокуса «Да» в подтверждении распознанной команды Windows."""
import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


class VoiceCommandYesFocusTests(unittest.TestCase):
    def test_russian_question_focuses_default_yes(self):
        helper = next(node for node in TREE.body if isinstance(node, ast.FunctionDef)
                      and node.name == "russian_question")
        fragment = ast.get_source_segment(SOURCE, helper)
        self.assertIn("dialog.setDefaultButton(default)", fragment)
        self.assertIn("if default == QMessageBox.StandardButton.Yes:", fragment)
        self.assertIn("yes_button.setFocus()", fragment)
        self.assertIn("dialog.setEscapeButton(QMessageBox.StandardButton.No)", fragment)

    def test_recognized_windows_voice_confirmation_defaults_yes(self):
        self.assertIn(
            "Подтверждение команды Николаса", SOURCE
        )
        start = SOURCE.index('question = ("Подтверждение команды Николаса"')
        confirmation = SOURCE.index("approved = russian_question(", start)
        snippet = SOURCE[confirmation:confirmation + 300]
        self.assertIn("QMessageBox.StandardButton.Yes,", snippet)
        self.assertIn(") == QMessageBox.StandardButton.Yes", snippet)

    def test_deletion_confirmation_stays_default_no(self):
        start = SOURCE.index('approved = russian_question(self, "Удаление записи NPCore"')
        snippet = SOURCE[start:start + 260]
        self.assertIn("QMessageBox.StandardButton.No)", snippet)


if __name__ == "__main__":
    unittest.main()
