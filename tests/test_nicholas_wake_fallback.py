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
        branches = [node for node in ast.walk(handler)
                    if isinstance(node, ast.If) and ast.unparse(node.test) in
                    ("not self.rem.connected", "not wav")]
        self.assertEqual(len(branches), 3)
        for node in branches:
            with self.subTest(condition=ast.unparse(node.test), line=node.lineno):
                branch = node.body
                calls = [
                    ast.unparse(node.value) for node in branch
                    if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
                ]
                self.assertNotIn("dlg.hide()", calls)
                if "dlg.end_continuous_session()" in calls:
                    end = next(node for cls in tree.body if isinstance(cls, ast.ClassDef)
                               for node in cls.body if isinstance(node, ast.FunctionDef)
                               and cls.name == "NPCoreChatDialog" and node.name == "end_continuous_session")
                    self.assertIn("self.app.wake.resume()", ast.unparse(end))
                else:
                    self.assertIn("self._npcore_chat._resume_voice()", calls)


if __name__ == "__main__":
    unittest.main()
