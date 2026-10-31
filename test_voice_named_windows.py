import ast
import ctypes
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def isolated():
    names = {"requested_named_window_action", "execute_named_window_action"}
    values = {"WINDOW_CLOSE_NAME_FORMS", "NAMED_WINDOW_ACTIONS"}
    nodes = []
    for node in TREE.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id in values
                for t in node.targets):
            nodes.append(node)
    ctx = {
        "re": re, "IS_WIN": True, "ctypes": ctypes,
        "find_visible_window": Mock(return_value=(45, "Chrome — работа", "")),
        "available_windows_targets": Mock(return_value=[]),
        "bring_window_to_foreground": Mock(return_value=True),
        "normalize_allowed_programs": lambda entries: [],
        "WINDOW_NAME_ALIASES": {"хром": ("chrome.exe",), "браузер": ("chrome.exe",)},
        "WINDOW_BROWSER_IMAGES": frozenset(("chrome.exe", "msedge.exe", "firefox.exe")),
    }
    user = SimpleNamespace(
        ShowWindowAsync=Mock(return_value=1), PostMessageW=Mock(return_value=1),
    )
    ctx["ctypes"] = SimpleNamespace(windll=SimpleNamespace(user32=user))
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(SOURCE), "exec"), ctx)
    return ctx, user


class NamedWindowVoiceTests(unittest.TestCase):
    def test_spoken_commands_work_with_app_names_without_ai(self):
        parser = isolated()[0]["requested_named_window_action"]
        examples = {
            "Николас, сверни хром": ("window_minimize", "хром"),
            "Сверни окно хрома": ("window_minimize", "хром"),
            "Убери окно телеграма": ("window_minimize", "телеграм"),
            "Разверни Telegram": ("window_maximize", "telegram"),
            "Восстанови окно блокнота": ("window_restore", "блокнот"),
            "Покажи VS Code": ("window_focus", "vs code"),
            "Закрой калькулятор": ("window_close", "калькулятор"),
        }
        for phrase, expected in examples.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(parser(phrase), expected)

    def test_generic_dangerous_and_multi_action_phrases_are_not_named_operations(self):
        parser = isolated()[0]["requested_named_window_action"]
        for phrase in (
            "Не сворачивай хром", "Сверни все окна", "Сверни это окно",
            "Сверни хром и открой блокнот", "Закрой все процессы",
            "Сверни вкладку хрома", "Завершить процессы Chrome",
            "Вчера я свернул хром",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parser(phrase))

    def test_explicit_window_handle_is_used_for_minimize_maximize_restore_and_focus(self):
        ctx, user = isolated()
        execute = ctx["execute_named_window_action"]
        for action, flag in (
            ("window_minimize", 6), ("window_maximize", 3), ("window_restore", 9)
        ):
            with self.subTest(action=action):
                result = execute(action, "хром")
                self.assertIn("Chrome", result)
                user.ShowWindowAsync.assert_called_with(45, flag)
        execute("window_focus", "хром")
        ctx["bring_window_to_foreground"].assert_called_with(45)
        ctx["find_visible_window"].assert_called_with("хром", [], ())

    def test_untrusted_browser_title_is_not_treated_as_a_desktop_app(self):
        ctx, user = isolated()
        ctx["available_windows_targets"].return_value = [
            (41, "chrome.exe", "Photoshop — инструкция в браузере", "", "Chrome_WidgetWin_1"),
            (45, "photoshop.exe", "Photoshop", "", "PSMain"),
        ]
        outcome = ctx["execute_named_window_action"]("window_minimize", "photoshop")
        self.assertIn("Chrome", outcome)
        candidates = ctx["find_visible_window"].call_args.args[1]
        self.assertEqual([item[1] for item in candidates], ["photoshop.exe"])

    def test_close_is_wm_close_not_taskkill_or_force_terminate(self):
        ctx, user = isolated()
        outcome = ctx["execute_named_window_action"]("window_close", "хром")
        self.assertIn("запрос", outcome)
        user.PostMessageW.assert_called_once_with(45, 0x0010, 0, 0)
        source = ast.unparse(next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
                                  and n.name == "execute_named_window_action"))
        self.assertNotIn("subprocess", source)
        self.assertNotIn("TerminateProcess", source)

    def test_ambiguous_window_target_is_not_acted_on(self):
        ctx, user = isolated()
        ctx["find_visible_window"].return_value = (
            None, "", "Несколько окон подходят. Уточни приложение.")
        outcome = ctx["execute_named_window_action"]("window_close", "браузер")
        self.assertIn("Уточни", outcome)
        user.PostMessageW.assert_not_called()

    def test_voice_and_chat_use_same_local_routing_without_server(self):
        app = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
        dialog = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
        local_voice = ast.unparse(next(n for n in app.body if isinstance(n, ast.FunctionDef)
                                       and n.name == "_on_wake_detected"))
        local_chat = ast.unparse(next(n for n in dialog.body if isinstance(n, ast.FunctionDef)
                                      and n.name == "_handle_pc_command"))
        remote = ast.unparse(next(n for n in dialog.body if isinstance(n, ast.FunctionDef)
                                  and n.name == "pc_intent_result"))
        self.assertIn("requested_named_window_action(command)", local_voice)
        self.assertIn("requested_named_window_action(text)", local_chat)
        self.assertIn("execute_named_window_action", local_voice)
        self.assertIn("execute_named_window_action", local_chat)
        self.assertIn("data.get('intent') == 'windows_target'", remote)
        self.assertIn("data.get('target')", remote)


if __name__ == "__main__":
    unittest.main()
