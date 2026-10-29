import ast
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_helpers():
    tree = ast.parse((ROOT / "Nicholas.py").read_text(encoding="utf-8-sig"))
    names = {"allowed_program_for_phrase", "allowed_program_focus_for_phrase"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in names]
    if len(nodes) != 2:
        raise AssertionError("Функции голосового управления программами не найдены")
    namespace = {
        "re": re,
        "normalize_allowed_programs": lambda entries: entries,
    }
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(ROOT / "Nicholas.py"), "exec"), namespace)
    return namespace


class VoiceProgramPhrasesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.functions = load_helpers()
        cls.programs = [{"name": "Google Chrome", "path": "C:/Chrome.exe",
                         "aliases": ["гугл хром", "хром"]}]

    def test_polite_launch_commands(self):
        launch = self.functions["allowed_program_for_phrase"]
        for phrase in (
            "Николас, открой гугл хром",
            "Николас, можешь открыть гугл хром?",
            "Николас, будь добр, запусти хром, пожалуйста",
            "Николас — не мог бы открыть Chrome?",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(launch(phrase, self.programs), self.programs[0])

    def test_polite_focus_commands(self):
        focus = self.functions["allowed_program_focus_for_phrase"]
        for phrase in (
            "Николас, переключись на хром",
            "Николас, можешь переключиться на гугл хром?",
            "Николас, будь добр, покажи хром, пожалуйста",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(focus(phrase, self.programs), self.programs[0])

    def test_untrusted_commands_are_not_applications(self):
        launch = self.functions["allowed_program_for_phrase"]
        for phrase in ("удали файлы", "скачай программу", "выполни команду в терминале"):
            self.assertIsNone(launch(phrase, self.programs))


if __name__ == "__main__":
    unittest.main()
