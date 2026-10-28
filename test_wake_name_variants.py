import ast
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
listener = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasWakeListener")
listen = next(n for n in listener.body if isinstance(n, ast.FunctionDef) and n.name == "_listen")
source = ast.unparse(listen)


class WakeNameVariantsTests(unittest.TestCase):
    def test_alias_accepted_only_with_safe_whitelisted_command(self):
        self.assertIn("никола|николай", source)
        self.assertIn("parse_windows_pc_command", source)
        self.assertIn("action not in WINDOWS_PC_CONFIRM", source)
        self.assertIn("phrase = phrase[:alias.start(1)]", source)

    def test_no_replacement_of_exact_wake_detector(self):
        function = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                        and n.name == "contains_nicholas_wake")
        ns = {"re": re}
        exec(compile(ast.Module(body=[function], type_ignores=[]), "wake", "exec"), ns)
        self.assertTrue(ns["contains_nicholas_wake"]("Николас, открой калькулятор"))
        self.assertFalse(ns["contains_nicholas_wake"]("Николай, выключи компьютер"))


if __name__ == "__main__":
    unittest.main()
