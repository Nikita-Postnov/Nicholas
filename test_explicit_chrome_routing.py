import ast
import re
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))

def parsers():
    nodes = [node for node in TREE.body if isinstance(node, ast.FunctionDef) and
             node.name in ("parse_browser_open_intent", "explicit_chrome_request")]
    env = {"re": re}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(SOURCE), "exec"), env)
    return env

class ExplicitChromeRoutingTests(unittest.TestCase):
    def test_explicit_chrome_distinct_from_generic_browser(self):
        resolve = parsers()["explicit_chrome_request"]
        for command in ("Открой гугл хром", "Открой кукол хром",
                        "Николас, запусти Google Chrome"):
            self.assertTrue(resolve(command), command)
        for command in ("Откроем браузер", "Открой браузер",
                        "Как открыть Google Chrome?", "Завтра открой гугл хром"):
            self.assertFalse(resolve(command), command)

    def test_resolution_uses_fixed_chrome_executable_not_shell(self):
        func = next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
                    and n.name == "open_nicholas_browser")
        src = ast.unparse(func)
        self.assertIn('path.name.casefold() == "chrome.exe"', src)
        self.assertIn("shell=False", src)
        self.assertIn("App Paths", src)
        self.assertIn("webbrowser.open", src)

if __name__ == "__main__":
    unittest.main()
