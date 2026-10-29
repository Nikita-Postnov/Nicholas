import ast
import pathlib
import unittest


class TransparentPaintTest(unittest.TestCase):
    def test_transparent_frame_cleared_in_all_opacity_modes(self):
        source = pathlib.Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
        tree = ast.parse(source)
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "paint_with_opacity")
        body = ast.get_source_segment(source, fn)
        clear = "p.fillRect(widget.rect(), Qt.GlobalColor.transparent)"
        self.assertIn(clear, body)
        self.assertLess(body.index(clear), body.index("if op >= 0.995:"))
        self.assertIn("CompositionMode_Source", body)
        self.assertIn("CompositionMode_SourceOver", body)
        self.assertIn("img.fill(Qt.GlobalColor.transparent)", body)


if __name__ == "__main__":
    unittest.main()
