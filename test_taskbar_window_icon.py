import ast
import unittest
from pathlib import Path

SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def calls_in(node, method):
    return [
        item for item in ast.walk(node)
        if isinstance(item, ast.Call)
        and isinstance(item.func, ast.Attribute)
        and item.func.attr == method
    ]


class TaskbarWindowIconTests(unittest.TestCase):
    def test_app_has_icon_before_windows_are_constructed(self):
        main = next(node for node in TREE.body
                    if isinstance(node, ast.FunctionDef) and node.name == "main")
        statements = main.body
        icon_statements = [
            i for i, statement in enumerate(statements)
            if any(
                isinstance(call.func.value, ast.Name)
                and call.func.value.id == "app"
                for call in calls_in(statement, "setWindowIcon")
            )
        ]
        self.assertEqual(len(icon_statements), 1)
        self.assertIn("make_icon()", ast.unparse(statements[icon_statements[0]]))
        create_window = next(i for i, statement in enumerate(statements)
                             if "NicholasApp(" in ast.unparse(statement))
        self.assertLess(icon_statements[0], create_window)

    def test_npcore_chat_has_explicit_taskbar_icon(self):
        chat = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                    and node.name == "NPCoreChatDialog")
        initializer = next(node for node in chat.body if isinstance(node, ast.FunctionDef)
                           and node.name == "__init__")
        icon_calls = calls_in(initializer, "setWindowIcon")
        self.assertEqual(len(icon_calls), 1)
        self.assertEqual(ast.unparse(icon_calls[0]), "self.setWindowIcon(make_icon())")

    def test_taskbar_icon_is_shared_with_tray(self):
        pet = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                   and node.name == "NicholasApp")
        source = ast.unparse(pet)
        self.assertIn("QSystemTrayIcon(make_icon(), self)", source)
        self.assertIn("def make_icon(", SOURCE.read_text(encoding="utf-8-sig"))


if __name__ == "__main__":
    unittest.main()
