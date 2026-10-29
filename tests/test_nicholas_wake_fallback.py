import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class WakeFallbackTests(unittest.TestCase):
    def test_unavailable_npcore_and_missing_audio_release_listener(self):
        tree = ast.parse((ROOT / "Nicholas.py").read_text(encoding="utf-8-sig"))
        handlers = [
            node for cls in tree.body if isinstance(cls, ast.ClassDef)
            for node in cls.body if isinstance(node, ast.FunctionDef)
            and node.name == "_on_wake_detected"
        ]
        self.assertEqual(len(handlers), 1)
        handler = handlers[0]
        conditions = {
            ast.unparse(node.test): node for node in ast.walk(handler)
            if isinstance(node, ast.If)
        }
        for condition in ("not self.rem.connected", "not wav"):
            with self.subTest(condition=condition):
                branch = conditions[condition].body
                calls = [
                    ast.unparse(node.value) for node in branch
                    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                ]
                self.assertIn("dlg.hide()", calls)
                self.assertIn("self.wake.resume()", calls)
                self.assertLess(calls.index("dlg.hide()"), calls.index("self.wake.resume()"))


if __name__ == "__main__":
    unittest.main()
