import ast
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
nodes = [n for n in tree.body if isinstance(n, (ast.Assign, ast.FunctionDef)) and
         ((isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "WINDOWS_PC_PHRASES" for t in n.targets)) or
          (isinstance(n, ast.FunctionDef) and n.name == "parse_windows_pc_command"))]
ns = {"re": re}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "minimize_test", "exec"), ns)

class WindowMinimizePhraseTests(unittest.TestCase):
    def test_explicit_open_window_command(self):
        parse = ns["parse_windows_pc_command"]
        for phrase in ("Николас, сверни открытое окно", "сверни окно", "сверни активное окно"):
            self.assertEqual(parse(phrase), "window_minimize")

    def test_negations_and_compounds_do_not_execute(self):
        parse = ns["parse_windows_pc_command"]
        for phrase in ("не сворачивай открытое окно", "сверни окно и выключи компьютер"):
            self.assertIsNone(parse(phrase))

if __name__ == "__main__":
    unittest.main()
