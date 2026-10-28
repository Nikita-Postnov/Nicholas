import ast
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
selected = [n for n in tree.body if isinstance(n, ast.FunctionDef)
            and n.name in ("nicholas_wake_match", "contains_nicholas_wake", "remaining_nicholas_command")]
namespace = {"re": re, "WINDOWS_PC_TITLES": {"calculator": "Калькулятор", "shutdown": "Выключить"},
             "WINDOWS_PC_CONFIRM": {"shutdown": ("Выключить", "Подтвердите")},
             "parse_windows_pc_command": lambda text: {
                 "открой калькулятор": "calculator",
                 "выключи компьютер": "shutdown",
             }.get(text)}
exec(compile(ast.Module(body=selected, type_ignores=[]), "wake_variants", "exec"), namespace)
wake = namespace["contains_nicholas_wake"]
remaining = namespace["remaining_nicholas_command"]


class WakeNameVariantsTests(unittest.TestCase):
    def test_exact_name_still_recognized(self):
        self.assertTrue(wake("Николас, открой калькулятор"))
        self.assertEqual(remaining("Николас, открой калькулятор"), "открой калькулятор")
        self.assertTrue(wake("Николас"))

    def test_safe_command_with_narrow_name_variant(self):
        for name in ("Никола", "Николай"):
            self.assertTrue(wake(name + ", открой калькулятор"))
            self.assertEqual(remaining(name + ", открой калькулятор"), "открой калькулятор")

    def test_unsafe_and_incidental_mentions_rejected(self):
        for phrase in ("Николай, выключи компьютер", "Привет, Николай, открой калькулятор",
                       "Никола, расскажи секрет", "Николай", "Николасов"):
            self.assertFalse(wake(phrase), phrase)


if __name__ == "__main__":
    unittest.main()
