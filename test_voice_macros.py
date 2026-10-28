import ast
import re
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
parts = [node for node in tree.body if (
    isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ("CUSTOM_VOICE_ACTIONS", "WINDOWS_PC_PHRASES") for t in node.targets))
    or (isinstance(node, ast.FunctionDef) and node.name in ("normalize_voice_macros", "parse_windows_pc_command"))]
namespace = {"re": re}
exec(compile(ast.Module(body=parts, type_ignores=[]), "Nicholas.py", "exec"), namespace)
namespace["normalize_voice_aliases"] = lambda value: {}
normalize = namespace["normalize_voice_macros"]


class VoiceMacroTests(unittest.TestCase):
    def test_accept_safe_limited_sequences(self):
        self.assertEqual(normalize({"рабочий режим": ["calculator", "notepad"]}),
                         {"рабочий режим": ["calculator", "notepad"]})

    def test_reject_destructive_arbitrary_and_oversized_sequences(self):
        self.assertEqual(normalize({"опасно": ["shutdown"], "команда": ["notepad", "shutdown"],
                                    "слишком много": ["notepad"] * 6,
                                    "запусти": ["powershell.exe"]}), {})

    def test_built_in_names_cannot_be_overridden(self):
        self.assertEqual(normalize({"открой калькулятор": ["notepad"]}), {})

    def test_wake_handler_checks_macro_before_normal_command(self):
        app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
        handler = next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "_on_wake_detected")
        code = ast.unparse(handler)
        self.assertLess(code.index("self._run_voice_macro(command)"), code.index("parse_windows_pc_command(command"))
        runner = next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "_run_voice_macro")
        self.assertIn("break", ast.unparse(runner))


if __name__ == "__main__":
    unittest.main()
