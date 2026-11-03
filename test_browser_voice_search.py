"""Тест поиска через браузер по умолчанию, без Qt и сети."""
import ast
import re
import unittest
from pathlib import Path
from urllib.parse import urlparse, parse_qs


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
NAMES = {"parse_nicholas_web_search", "open_nicholas_web_search"}
PARTS = [node for node in TREE.body
         if isinstance(node, ast.FunctionDef) and node.name in NAMES]
assert len(PARTS) == len(NAMES)
SCOPE = {"re": re}
exec(compile(ast.Module(body=PARTS, type_ignores=[]), "Nicholas.py", "exec"), SCOPE)
parse = SCOPE["parse_nicholas_web_search"]
open_search = SCOPE["open_nicholas_web_search"]


class NicholasBrowserSearchTests(unittest.TestCase):
    def test_spoken_search_variants(self):
        examples = {
            "Ник, найди про квантовые компьютеры": "квантовые компьютеры",
            "Николас, поищи Python asyncio": "Python asyncio",
            "Ник, найди в интернете погоду в Москве": "погоду в Москве",
            "Николас, найди информацию о нейросетях": "нейросетях",
            "Ник, загугли PySide6": "PySide6",
            "найди про Python 3.14": "Python 3.14",
            "поищи в браузере ChatGPT": "ChatGPT",
            "найди по теме автоматизация тестирования": "автоматизация тестирования",
        }
        for phrase, expected in examples.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(parse(phrase), expected)

    def test_no_search_for_general_chat_or_incomplete_request(self):
        for phrase in (
            "Ник, открой калькулятор", "Ник, открой браузер",
            "Ник, найди", "Ник, поищи", "Как найти информацию?",
            "Ник, найди что-нибудь", "Ник, найди завтра музыку",
            "Ник, найди Python; выключи компьютер",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse(phrase))

    def test_encodes_unicode_and_symbols_and_uses_default_browser(self):
        called = []
        response = open_search("C++ Python & тесты", opener=lambda url: called.append(url) or True)
        self.assertIn("Ищу в интернете", response)
        self.assertEqual(len(called), 1)
        parsed = urlparse(called[0])
        self.assertEqual(parsed.scheme, "https")
        self.assertEqual(parsed.hostname, "www.google.com")
        self.assertEqual(parse_qs(parsed.query)["q"], ["C++ Python & тесты"])

    def test_no_shell_or_arbitrary_execution(self):
        self.assertNotIn("subprocess", ast.get_source_segment(
            SOURCE, next(node for node in PARTS if node.name == "open_nicholas_web_search")))
        self.assertEqual(open_search("Python", opener=lambda url: False),
                         "Не удалось открыть браузер по умолчанию.")

    def test_voice_and_text_routes_share_handler(self):
        chat = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                    and node.name == "NPCoreChatDialog")
        handler = next(node for node in chat.body if isinstance(node, ast.FunctionDef)
                       and node.name == "_handle_pc_command")
        source = ast.get_source_segment(SOURCE, handler)
        self.assertIn("parse_nicholas_web_search(text)", source)
        self.assertIn("open_nicholas_web_search(search_query)", source)
        self.assertIn("if is_voice else", source)


if __name__ == "__main__":
    unittest.main()
