import ast
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
definition = next(node for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(target, ast.Name) and target.id == "WINDOWS_PC_PHRASES" for target in node.targets))
phrases = ast.literal_eval(definition.value)
parser = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "parse_windows_pc_command")
namespace = {"re": re, "WINDOWS_PC_PHRASES": phrases}
exec(compile(ast.Module(body=[parser], type_ignores=[]), "Nicholas.py", "exec"), namespace)
parse = namespace["parse_windows_pc_command"]


class NaturalWindowPhrasesTests(unittest.TestCase):
    def test_safe_spoken_window_variants(self):
        self.assertEqual(parse("Николас, сверни это окно"), "window_minimize")
        self.assertEqual(parse("Николас, убери это окно"), "window_minimize")
        self.assertEqual(parse("Разверни это окно"), "window_maximize")
        self.assertEqual(parse("Восстанови это окно"), "window_restore")

    def test_additional_natural_window_actions(self):
        self.assertEqual(parse("Убери окно с экрана"), "window_minimize")
        self.assertEqual(parse("Спрячь текущее окно"), "window_minimize")
        self.assertEqual(parse("Сверни программу"), "window_minimize")
        self.assertEqual(parse("Закрой программу"), "window_close")
        self.assertEqual(parse("Сделай окно на весь экран"), "window_maximize")
        self.assertEqual(parse("Верни обычный вид окна"), "window_restore")

    def test_compounds_and_negation_rejected(self):
        self.assertIsNone(parse("Не сворачивай это окно"))
        self.assertIsNone(parse("Сверни это окно и выключи компьютер"))
        self.assertIsNone(parse("Разверни это окно затем заблокируй компьютер"))


if __name__ == "__main__":
    unittest.main()
