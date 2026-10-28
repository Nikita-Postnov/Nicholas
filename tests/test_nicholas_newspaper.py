"""Regression checks for the small newspaper drawn by Nicholas."""
import ast
from pathlib import Path
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
DRAW = next(
    item for item in TREE.body
    if isinstance(item, ast.FunctionDef) and item.name == "_draw_newspaper"
)
CODE = ast.unparse(DRAW)


class TestNewspaperLegibility(unittest.TestCase):
    def test_masthead_uses_readable_font_and_short_title(self):
        self.assertIn("QFont('Segoe UI')", CODE)
        self.assertIn("f.setStyleHint(QFont.StyleHint.SansSerif)", CODE)
        self.assertIn("f.setPixelSize(10)", CODE)
        self.assertIn("f.setBold(True)", CODE)
        self.assertIn("p.drawText(header, Qt.AlignmentFlag.AlignCenter, 'NP TIMES')", CODE)
        self.assertNotIn("NP::TIMES", CODE)
        self.assertNotIn("f.setPixelSize(6)", CODE)

    def test_masthead_is_high_contrast_and_uses_more_height(self):
        self.assertIn("r.width() - 2, 12.5", CODE)
        self.assertIn("p.setBrush(_c('#172332'))", CODE)
        self.assertIn("p.setPen(_c('#ffffff'))", CODE)
        self.assertLess(CODE.index("p.drawRect(header)"), CODE.index("p.drawText(header"))
        self.assertLess(CODE.index("p.drawText(header"), CODE.index("for col_x in"))

    def test_decorative_lines_clear_the_masthead_without_resizing_character(self):
        self.assertIn("QRectF(-28, -121 + off, 56, 40)", CODE)
        self.assertIn("r.top() + 16 + k * 4.6", CODE)
        self.assertIn("range(5)", CODE)


if __name__ == "__main__":
    unittest.main()
