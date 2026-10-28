import ast
import re
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py")
tree = ast.parse(source.read_text(encoding="utf-8"))
nodes = [n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.Assign)) and (
    isinstance(n, ast.FunctionDef) and n.name in ("normalize_voice_aliases", "parse_windows_pc_command") or
    isinstance(n, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("CUSTOM_VOICE_ACTIONS", "WINDOWS_PC_PHRASES") for t in n.targets)
)]
namespace = {"re": re}
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), namespace)
parse = namespace["parse_windows_pc_command"]
normalize = namespace["normalize_voice_aliases"]


class CustomVoiceAliasTests(unittest.TestCase):
    def test_custom_phrase_maps_to_allowed_safe_action(self):
        aliases = {"мой блокнот": "notepad"}
        self.assertEqual(parse("Николас, мой блокнот", aliases), "notepad")
        self.assertIsNone(parse("Николас, мой блокнот и выключи компьютер", aliases))

    def test_custom_alias_cannot_disable_confirmation(self):
        self.assertEqual(normalize({"выключай все": "shutdown"}), {})
        self.assertIsNone(parse("выключай все", {"выключай все": "shutdown"}))

    def test_invalid_and_ambiguous_phrases_rejected(self):
        self.assertEqual(normalize({"удали; файлы": "notepad", "a": "notepad", "сверни окно": "unknown"}), {})
        self.assertEqual(parse("открой калькулятор", {"открой калькулятор": "notepad"}), "calculator")

    def test_single_alias_removal_requires_confirmation(self):
        app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
        remove = next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "_remove_voice_alias")
        source = ast.unparse(remove)
        self.assertIn("russian_question", source)
        self.assertIn("aliases.pop(phrase)", source)
        self.assertIn('self._set(\'voice_aliases\', aliases)', source)
        self.assertIn("StandardButton.No", source)

    def test_custom_alias_cannot_shadow_saved_macro(self):
        app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
        method = next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "_add_voice_alias")
        code = ast.unparse(method)
        self.assertIn("normalize_voice_macros(self.state.get('voice_macros', {}))", code)

    def test_settings_entrypoints_exist(self):
        app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
        names = {m.name for m in app.body if isinstance(m, ast.FunctionDef)}
        self.assertIn("_add_voice_alias", names)
        self.assertIn("_clear_voice_aliases", names)
        self.assertIn("_remove_voice_alias", names)


if __name__ == "__main__":
    unittest.main()
