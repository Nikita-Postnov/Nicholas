import ast
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
selected = [node for node in tree.body if isinstance(node, (ast.Assign, ast.FunctionDef)) and
            ((isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "WINDOWS_PC_PHRASES" for t in node.targets)) or
             (isinstance(node, ast.FunctionDef) and node.name == "parse_windows_pc_command"))]
ns = {"re": re}
exec(compile(ast.Module(body=selected, type_ignores=[]), "local_commands", "exec"), ns)
parse = ns["parse_windows_pc_command"]


class DirectSafeAppPhrasesTests(unittest.TestCase):
    def test_calculator_infinitive_is_local(self):
        for phrase in ("открыть калькулятор", "Открой калькулятор",
                       "Николас, открыть калькулятор", "включить калькулятор"):
            self.assertEqual(parse(phrase), "calculator", phrase)

    def test_other_safe_apps(self):
        self.assertEqual(parse("открыть блокнот"), "notepad")
        self.assertEqual(parse("открыть проводник"), "explorer")

    def test_noncommands_still_rejected(self):
        for phrase in ("не открывай калькулятор", "хочу открыть калькулятор",
                       "открыть калькулятор и выключить компьютер"):
            self.assertIsNone(parse(phrase), phrase)


if __name__ == "__main__":
    unittest.main()
