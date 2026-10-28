import ast
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
tree = ast.parse(source)
names = {"WINDOWS_PC_PHRASES", "WINDOWS_PC_TITLES", "CUSTOM_VOICE_ACTIONS"}
nodes = [n for n in tree.body if isinstance(n, ast.Assign) and
         any(isinstance(t, ast.Name) and t.id in names for t in n.targets)]
ns = {}
exec(compile(ast.Module(body=nodes, type_ignores=[]), "Nicholas.py", "exec"), ns)


class CloseWindowRoutingTests(unittest.TestCase):
    def test_close_window_recognized_as_local_action(self):
        self.assertIn("закрой активное окно", ns["WINDOWS_PC_PHRASES"]["window_close"])
        self.assertIn("window_close", ns["WINDOWS_PC_TITLES"])
        self.assertIn("window_close", ns["CUSTOM_VOICE_ACTIONS"])

    def test_close_uses_window_message_without_force_kill(self):
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                  and n.name == "execute_windows_pc_command")
        body = ast.unparse(fn)
        self.assertIn('action == \'window_close\'', body)
        self.assertIn("PostMessageW(hwnd, 16, 0, 0)", body)
        self.assertNotIn("taskkill", body)


if __name__ == "__main__":
    unittest.main()
