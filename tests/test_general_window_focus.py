import ast
import ntpath
import re
import unittest
from pathlib import Path
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


def load_window_focus_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))
    names = {
        "requested_window_focus_target",
        "find_visible_window",
        "focus_visible_window_command",
    }
    nodes = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            nodes.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in {
                "WINDOW_NAME_ALIASES", "WINDOW_LOCALIZED_TITLES", "WINDOW_PACKAGED_CLASSES", "WINDOW_BROWSER_IMAGES"
            }
            for target in node.targets
        ):
            nodes.append(node)
    isolated = ast.Module(body=nodes, type_ignores=[])
    ast.fix_missing_locations(isolated)
    context = {
        "re": re,
        "ntpath": ntpath,
        "IS_WIN": True,
        "normalize_allowed_programs": lambda programs: programs,
        "available_windows_targets": lambda: [],
        "bring_window_to_foreground": lambda hwnd: True,
    }
    exec(compile(isolated, str(SOURCE), "exec"), context)
    return context


class GeneralWindowFocusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.functions = load_window_focus_helpers()

    def test_spoken_and_typed_switch_commands(self):
        parse = self.functions["requested_window_focus_target"]
        self.assertEqual(parse("Николас, переключись на Chrome"), ("chrome", True))
        self.assertEqual(parse("Переключи на Choice"), ("choice", True))
        self.assertEqual(parse("Перейди в VS Code"), ("vs code", True))
        self.assertEqual(parse("Покажи окно LaptopCare"), ("laptopcare", True))
        self.assertEqual(parse("Выведи Telegram на передний план"), ("telegram", True))
        self.assertEqual(parse("Покажи Choice"), ("choice", False))

    def test_npcore_tasks_and_explanatory_questions_not_intercepted(self):
        parse = self.functions["requested_window_focus_target"]
        for phrase in (
            "Покажи просроченные задачи",
            "Переключись на вторую задачу",
            "Покажи мои напоминания",
            "Расскажи про терминал",
            "Какие задачи на сегодня?",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(parse(phrase))

    def test_exact_process_stem_has_priority_over_window_title(self):
        find = self.functions["find_visible_window"]
        result = find("Chrome", [
            (1, "notes.exe", "Статья о Chrome", "C:\\notes.exe"),
            (2, "chrome.exe", "Новости", "C:\\chrome.exe"),
        ])
        self.assertEqual(result, (2, "Новости", ""))

    def test_russian_aliases_and_custom_portable_app_names(self):
        find = self.functions["find_visible_window"]
        self.assertEqual(find("хром", [(4, "chrome.exe", "Главная", "C:\\chrome.exe")])[0], 4)
        self.assertEqual(find("Заметки", [(9, "NP_Notes.exe", "Записи", "C:\\NP_Notes.exe")])[0], 9)
        self.assertEqual(find("LaptopCare", [(7, "NP_LaptopCare.exe", "LaptopCare", "C:\\NP_LaptopCare.exe")])[0], 7)

    def test_english_calculator_applicationframe_is_found(self):
        find = self.functions["find_visible_window"]
        windows = [
            (10, "chrome.exe", "Calculator — web", r"C:\\chrome.exe", "Chrome_WidgetWin_1"),
            (12, "applicationframehost.exe", "Calculator", r"C:\\Windows\\ApplicationFrameHost.exe", "ApplicationFrameWindow"),
        ]
        self.assertEqual(find("калькулятор", windows)[0], 12)
        self.assertEqual(find("калькулятор", [(13, "", "Calculator", "", "ApplicationFrameWindow")])[0], 13)

    def test_localized_title_unknown_process_and_browser_excluded(self):
        find = self.functions["find_visible_window"]
        self.assertEqual(find("калькулятор", [
            (91, "calculatorhost.exe", "Calculator", r"C:\\Apps\\calculatorhost.exe", "CustomWinUI")
        ])[0], 91)
        self.assertIsNone(find("калькулятор", [
            (92, "chrome.exe", "Calculator", r"C:\\Chrome\\chrome.exe", "Chrome_WidgetWin_1")
        ])[0])

    def test_title_matching_handles_arbitrary_windows(self):
        find = self.functions["find_visible_window"]
        self.assertEqual(find("Telegram", [(10, "other.exe", "Telegram", "C:\\other.exe")])[0], 10)
        self.assertEqual(find("Бухгалтерия", [(11, "1cv8.exe", "Бухгалтерия предприятия", "C:\\1cv8.exe")])[0], 11)

    def test_configured_program_alias_matches_exact_executable(self):
        find = self.functions["find_visible_window"]
        allowed = [{"name": "Мой редактор", "path": "D:\\Apps\\editor.exe", "aliases": ["редактор"]}]
        candidates = [
            (1, "editor.exe", "Другой редактор", "C:\\Apps\\editor.exe"),
            (2, "editor.exe", "Рабочий документ", "D:\\Apps\\editor.exe"),
        ]
        self.assertEqual(find("редактор", candidates, allowed)[0], 2)

    def test_multiple_different_apps_report_ambiguity(self):
        find = self.functions["find_visible_window"]
        chosen = find("отчёт", [
            (10, "excel.exe", "Отчёт - Excel", "C:\\excel.exe"),
            (20, "browser.exe", "Отчёт - Браузер", "C:\\browser.exe"),
        ])
        self.assertIsNone(chosen[0])
        self.assertIn("несколько", chosen[2])

    def test_same_app_multiple_windows_selects_topmost(self):
        find = self.functions["find_visible_window"]
        candidates = [(10, "chrome.exe", "Окно 1", ""), (20, "chrome.exe", "Окно 2", "")]
        self.assertEqual(find("хром", candidates)[0], 10)

    def test_no_matching_window_has_no_side_effects(self):
        fn = self.functions["focus_visible_window_command"]
        self.functions["available_windows_targets"] = lambda: []
        self.assertIn("Не нашёл", fn.__class__(fn.__code__, self.functions)("переключись на Photoshop"))
        self.assertIsNone(fn.__class__(fn.__code__, self.functions)("Покажи задачи за неделю"))

    def test_success_only_activates_existing_window(self):
        fn = self.functions["focus_visible_window_command"]
        self.functions["available_windows_targets"] = lambda: [
            (73, "chrome.exe", "Рабочее окно", "C:\\chrome.exe")
        ]
        focus = Mock(return_value=True)
        self.functions["bring_window_to_foreground"] = focus
        result = fn.__class__(fn.__code__, self.functions)("Переключись на Chrome")
        self.assertIn("Переключился", result)
        focus.assert_called_once_with(73)

    def test_foreground_denied_reports_failure(self):
        fn = self.functions["focus_visible_window_command"]
        self.functions["available_windows_targets"] = lambda: [
            (73, "chrome.exe", "Рабочее окно", "C:\\chrome.exe")
        ]
        self.functions["bring_window_to_foreground"] = lambda hwnd: False
        result = fn.__class__(fn.__code__, self.functions)("Переключись на Chrome")
        self.assertIn("Windows не разрешила", result)


if __name__ == "__main__":
    unittest.main()
