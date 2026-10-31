import ast
import ntpath
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

TREE = ast.parse((Path(__file__).resolve().parent / "Nicholas.py").read_text(encoding="utf-8"))
FUNCTIONS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
CLASS = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
METHODS = {n.name: n for n in CLASS.body if isinstance(n, ast.FunctionDef)}
SCOPE = {"ntpath": ntpath, "re": re}
for node in TREE.body:
    if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in
            ("WINDOW_BROWSER_IMAGES", "WINDOW_PACKAGED_CLASSES")
            for target in node.targets):
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<focus-values>", "exec"), SCOPE)
for name in ("normalize_allowed_programs", "allowed_program_focus_for_phrase",
             "focus_allowed_program_window", "builtin_window_matches"):
    exec(compile(ast.Module(body=[FUNCTIONS[name]], type_ignores=[]), "<focus>", "exec"), SCOPE)


class ForegroundWindowsTests(unittest.TestCase):
    def setUp(self):
        self.app = {"name": "1С", "path": r"C:\Programs\1C\1cv8.exe"}
        self.entries = [self.app]

    def test_supported_direct_voice_phrases(self):
        parse = SCOPE["allowed_program_focus_for_phrase"]
        for text in ("Николас, выведи 1С на первый план",
                     "Выведи 1С на передний план",
                     "Подними 1С на первый план",
                     "Выведи окно 1С",
                     "Покажи окно 1С",
                     "Переключись на 1С"):
            with self.subTest(text=text):
                self.assertEqual(parse(text, self.entries), self.app)
        for text in ("Выведи 1С и удали файлы",
                     "Покажи неизвестное приложение", "Открой 1С",
                     "Выведи 1С на первый план; запусти cmd"):
            with self.subTest(text=text):
                self.assertIsNone(parse(text, self.entries))

    def test_only_approved_executable_window_can_be_focused(self):
        find = SCOPE["focus_allowed_program_window"]
        fake = (81, "1cv8.exe", "1С", r"C:\Temp\1cv8.exe")
        approved = (52, "1cv8.exe", "1С", r"C:\Programs\1C\1cv8.exe")
        self.assertEqual(find(self.app, [fake, approved]), 52)
        self.assertIsNone(find(self.app, [fake]))

    def test_builtin_foreground_voice_phrases(self):
        ns = {"re": re}
        vars_to_load = []
        for node in TREE.body:
            if isinstance(node, ast.Assign) and any(
                    isinstance(target, ast.Name) and target.id == "WINDOWS_PC_PHRASES"
                    for target in node.targets):
                vars_to_load.append(node)
        vars_to_load.append(FUNCTIONS["parse_windows_pc_command"])
        exec(compile(ast.Module(body=vars_to_load, type_ignores=[]),
                     "<builtin-foreground>", "exec"), ns)
        parse = ns["parse_windows_pc_command"]
        self.assertEqual(parse("Николас, выведи калькулятор на первый план"), "focus_calculator")
        self.assertEqual(parse("Переключись на блокнот"), "focus_notepad")
        self.assertEqual(parse("Выведи проводник на первый план"), "focus_explorer")
        self.assertEqual(parse("Верни окно диспетчера задач"), "focus_taskmgr")

    def test_builtin_process_matching_not_based_only_on_caption(self):
        match = SCOPE["builtin_window_matches"]
        self.assertTrue(match("calculator", (15, "CalculatorApp.exe", "Калькулятор")))
        self.assertTrue(match("notepad", (16, "notepad.exe", "Без имени — Блокнот")))
        self.assertFalse(match("calculator", (17, "evil.exe", "Калькулятор")))
        self.assertTrue(match("calculator", (19, "applicationframehost.exe", "Calculator", "",
                                            "ApplicationFrameWindow")))
        self.assertFalse(match("calculator", (20, "chrome.exe", "Calculator", "",
                                             "Chrome_WidgetWin_1")))
        self.assertFalse(match("notepad", (18, "cmd.exe", "Блокнот")))

    def test_launch_focus_is_deferred_and_bounded(self):
        callbacks = []
        def queue(delay, callback):
            self.assertEqual(delay, 250)
            callbacks.append(callback)
        candidates = Mock(side_effect=[[], [(42, "1cv8.exe", "1С", self.app["path"])]])
        activate = Mock(return_value=True)
        env = {"IS_WIN": True,
               "QTimer": SimpleNamespace(singleShot=queue),
               "available_windows_targets": candidates,
               "bring_window_to_foreground": activate,
               "OSError": OSError, "ValueError": ValueError, "AttributeError": AttributeError}
        method = METHODS["_focus_window_when_ready"]
        exec(compile(ast.Module(body=[method], type_ignores=[]), "<focus-after-launch>", "exec"), env)
        dummy = SimpleNamespace(_quitting=False)
        env["_focus_window_when_ready"](dummy, lambda x: x[0] == 42, attempts=3)
        callbacks.pop(0)()
        self.assertEqual(len(callbacks), 1)
        callbacks.pop(0)()
        self.assertFalse(callbacks)
        activate.assert_called_once_with(42)
        self.assertEqual(candidates.call_count, 2)

    def test_no_foreground_change_on_other_platforms(self):
        queue = Mock()
        env = {"IS_WIN": False, "QTimer": SimpleNamespace(singleShot=queue)}
        node = METHODS["_focus_window_when_ready"]
        exec(compile(ast.Module(body=[node], type_ignores=[]), "<focus-other-platform>", "exec"), env)
        env["_focus_window_when_ready"](SimpleNamespace(), lambda _: True)
        queue.assert_not_called()


if __name__ == "__main__":
    unittest.main()
