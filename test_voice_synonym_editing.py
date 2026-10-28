import ast
import re
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py")
tree = ast.parse(source.read_text(encoding="utf-8"))
nodes = [node for node in tree.body if (
    isinstance(node, ast.Assign) and
    any(isinstance(t, ast.Name) and t.id in ("CUSTOM_VOICE_ACTIONS", "WINDOWS_PC_PHRASES")
        for t in node.targets)
) or (
    isinstance(node, ast.FunctionDef) and
    node.name in ("normalize_voice_aliases", "parse_windows_pc_command")
)]
ns = {"re": re}
exec(compile(ast.Module(body=nodes, type_ignores=[]), str(source), "exec"), ns)


class ExpandedVoiceSynonymsTests(unittest.TestCase):
    def test_all_new_safe_actions_are_available(self):
        for action in (
            "taskmgr", "settings", "volume_up", "volume_down", "volume_toggle",
            "focus_browser", "focus_code", "media_play_pause",
            "media_next", "media_previous",
        ):
            self.assertIn(action, ns["CUSTOM_VOICE_ACTIONS"])
            self.assertEqual(ns["normalize_voice_aliases"]({"мой приказ": action}),
                             {"мой приказ": action})
            self.assertEqual(ns["parse_windows_pc_command"]("Николас, мой приказ",
                             {"мой приказ": action}), action)

    def test_dangerous_actions_not_available(self):
        for action in ("shutdown", "restart", "sleep", "lock", "powershell"):
            self.assertNotIn(action, ns["CUSTOM_VOICE_ACTIONS"])
            self.assertEqual(ns["normalize_voice_aliases"]({"опасная команда": action}), {})

    def test_builtin_commands_take_precedence(self):
        self.assertEqual(
            ns["parse_windows_pc_command"]("открой калькулятор",
                                           {"открой калькулятор": "notepad"}),
            "calculator",
        )

    def test_editing_menu_is_wired(self):
        app = next(n for n in tree.body if isinstance(n, ast.ClassDef)
                   and n.name == "NicholasApp")
        methods = {n.name: ast.unparse(n) for n in app.body
                   if isinstance(n, ast.FunctionDef)}
        self.assertIn("_edit_voice_alias", methods)
        self.assertIn('self._set(\'voice_aliases\', aliases)', methods["_edit_voice_alias"])
        self.assertIn("parse_windows_pc_command(new_name)", methods["_edit_voice_alias"])
        self.assertIn("normalize_voice_macros", methods["_edit_voice_alias"])
        self.assertIn("self._edit_voice_alias", methods["_menu"] if "_menu" in methods else
                      "\n".join(methods.values()))


if __name__ == "__main__":
    unittest.main()
