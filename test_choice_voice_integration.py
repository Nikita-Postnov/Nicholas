import ast
import re
import unittest
from pathlib import Path


tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
nodes = [node for node in tree.body
         if isinstance(node, ast.FunctionDef) and node.name == "parse_choice_voice_command"]
scope = {"re": re}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "choice_voice", "exec"), scope)
parse = scope["parse_choice_voice_command"]


class ChoiceVoiceTests(unittest.TestCase):
    def test_start_stop_restart_and_status(self):
        self.assertEqual(parse("Ник, запусти Punto в Choice"), ("start", "punto"))
        self.assertEqual(parse("Николас, перезапусти пунто через чойс"), ("restart", "пунто"))
        self.assertEqual(parse("Останови приложение NP_Notes в Choice"), ("stop", "np_notes"))
        self.assertEqual(parse("проверь Nicholas в Choice"), ("status", "nicholas"))
        self.assertEqual(parse("Какие сейчас приложения запущены в Choice"), ("status", ""))

    def test_unrelated_pc_commands_unaffected(self):
        for phrase in ("Николас, выключи компьютер", "открой калькулятор", "закрой хром",
                       "не запускай Пунто в Choice", "запусти хром в Choice и блокнот"):
            self.assertIsNone(parse(phrase), phrase)


if __name__ == "__main__":
    unittest.main()
