import ast
import pathlib
import unittest


class TransparentPaintTest(unittest.TestCase):
    def test_all_frames_use_transparent_argb_source_compositing(self):
        source = pathlib.Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
        tree = ast.parse(source)
        fn = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "paint_with_opacity")
        body = ast.get_source_segment(source, fn)
        self.assertIn("QImage.Format.Format_ARGB32_Premultiplied", body)
        self.assertIn("img.fill(Qt.GlobalColor.transparent)", body)
        self.assertIn("q = QPainter(img)", body)
        self.assertIn("p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Source)", body)
        self.assertIn("p.setOpacity(op)", body)
        self.assertIn("p.drawImage(0, 0, img)", body)
        self.assertLess(body.index("img.fill(Qt.GlobalColor.transparent)"), body.index("q = QPainter(img)"))
        self.assertLess(body.index("q.end()"), body.index("p = QPainter(widget)"))
        self.assertNotIn("if op >= 0.995:", body)


if __name__ == "__main__":
    unittest.main()
