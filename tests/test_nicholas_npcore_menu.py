import ast
from pathlib import Path
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
APP = next(node for node in TREE.body
           if isinstance(node, ast.ClassDef) and node.name == "NicholasApp")
MENU = next(node for node in APP.body
            if isinstance(node, ast.FunctionDef) and node.name == "build_menu")


def calls(receiver, method):
    return [
        node for node in ast.walk(MENU)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == method
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == receiver
    ]


def call_labels(receiver, method):
    return [ast.unparse(node.args[0]) for node in calls(receiver, method) if node.args]


class NPCoreUnifiedMenuTests(unittest.TestCase):
    def test_exactly_one_npcore_top_level_menu(self):
        titles = call_labels("m", "addMenu")
        self.assertEqual(titles.count("'NPCore'"), 1)
        self.assertFalse(any("NPCore · задачи" in name for name in titles))
        self.assertFalse(any("Напоминания из бота" in name for name in titles))

    def test_capture_chat_are_under_npcore_not_root(self):
        actions = calls("npcore", "addAction")
        self.assertTrue(any("Записать в NPCore" in ast.unparse(c)
                            and "self.open_capture()" in ast.unparse(c) for c in actions))
        self.assertTrue(any("Разговор с Николасом" in ast.unparse(c)
                            and "self.open_npcore_chat" in ast.unparse(c) for c in actions))
        self.assertFalse(any(
            "Записать в NPCore" in ast.unparse(c) or
            "Разговор с Николасом" in ast.unparse(c)
            for c in calls("m", "addAction")
        ))
        self.assertIn("HOTKEY_TEXT", ast.unparse(MENU))

    def test_tasks_reports_and_pairing_are_nested_under_npcore(self):
        self.assertIn("'Задачи и отчёты'", call_labels("npcore", "addMenu"))
        self.assertIn("'Подключение и напоминания'", call_labels("npcore", "addMenu"))
        self.assertIn("self.open_npcore_tasks", ast.unparse(MENU))
        self.assertIn('self.companion.report(\'morning\')', ast.unparse(MENU))
        self.assertIn('self.companion.report(\'evening\')', ast.unparse(MENU))
        self.assertIn("self.rem.status_line()", ast.unparse(MENU))
        self.assertIn("self.say_upcoming", ast.unparse(MENU))
        self.assertIn("self.ask_pair", ast.unparse(MENU))
        self.assertIn("self.unpair", ast.unparse(MENU))

    def test_connected_state_and_automatic_reports_are_preserved(self):
        code = ast.unparse(MENU)
        self.assertIn("cmenu.setEnabled(self.rem.connected)", code)
        self.assertIn("if self.rem.connected:", code)
        self.assertIn("npcore_daily_reports", code)
        self.assertIn('toggle.toggled.connect(lambda val: self._set(', code)

    def test_no_change_to_update_menu_and_other_integrations(self):
        code = ast.unparse(MENU)
        self.assertIn("m.addMenu('LaptopCare')", code)
        self.assertIn("Обновить с GitHub", code)
        self.assertIn("settings.addMenu('Звуки для спокойствия')", code)
        self.assertEqual(len(call_labels("m", "addMenu")), len(set(call_labels("m", "addMenu"))))

    def test_error_messages_point_to_new_menu(self):
        self.assertIn("NPCore → Подключение и напоминания", SOURCE)
        self.assertNotIn("меню «Напоминания из бота»", SOURCE)


if __name__ == "__main__":
    unittest.main()
