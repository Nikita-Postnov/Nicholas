import ast
import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def browser_parser():
    function = next(node for node in TREE.body
                    if isinstance(node, ast.FunctionDef)
                    and node.name == "parse_browser_open_intent")
    scope = {"re": re}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[function], type_ignores=[])),
                 str(SOURCE), "exec"), scope)
    return scope[function.name]


class BrowserOpenIntentTests(unittest.TestCase):
    def test_clear_immediate_requests(self):
        parse = browser_parser()
        for phrase in ("Открой браузер", "Откроем браузер", "Николас, открой гугл хром",
                       "Открой кукол хром", "Запусти Google Chrome"):
            with self.subTest(phrase=phrase):
                self.assertTrue(parse(phrase))

    def test_questions_and_delayed_intentions_do_not_execute(self):
        parse = browser_parser()
        for phrase in ("Как открыть браузер?", "Я открою браузер",
                       "Завтра открой браузер", "Не открывай браузер",
                       "Если сможешь, открой браузер", "Открой все приложения"):
            with self.subTest(phrase=phrase):
                self.assertFalse(parse(phrase))

    def test_route_precedes_configuration_error(self):
        dialog = next(node for node in TREE.body
                      if isinstance(node, ast.ClassDef) and node.name == "NPCoreChatDialog")
        handler = next(node for node in dialog.body
                       if isinstance(node, ast.FunctionDef) and node.name == "_handle_pc_command")
        source = ast.unparse(handler)
        self.assertLess(source.index("parse_browser_open_intent(text)"),
                        source.index("program_phrase_needs_configuration(text"))


if __name__ == "__main__":
    unittest.main()
