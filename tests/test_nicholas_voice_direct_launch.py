import ast
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


class VoiceDirectLaunchTests(unittest.TestCase):
    def test_allowed_program_runs_before_chat(self):
        tree = ast.parse((ROOT / "Nicholas.py").read_text(encoding="utf-8-sig"))
        methods = [
            node for cls in tree.body if isinstance(cls, ast.ClassDef)
            for node in cls.body if isinstance(node, ast.FunctionDef)
            and node.name == "_on_wake_detected"
        ]
        self.assertEqual(len(methods), 1)
        statements = methods[0].body
        program_branch = next(node for node in statements if isinstance(node, ast.If)
                              and ast.unparse(node.test) == "program is not None")
        self.assertGreater(statements.index(program_branch),
                           next(i for i, node in enumerate(statements)
                                if isinstance(node, ast.Expr) and
                                ast.unparse(node.value) == "self.open_npcore_chat()"))
        source = ast.unparse(program_branch)
        self.assertIn("allowed_program_for_phrase", ast.unparse(methods[0]))
        self.assertIn("path.is_file()", source)
        self.assertIn("path.is_symlink()", source)
        self.assertIn("shell=False", source)
        self.assertIn("self._npcore_chat._resume_voice()", source)
        self.assertTrue(any(isinstance(node, ast.Return) for node in program_branch.body))


if __name__ == "__main__":
    unittest.main()
