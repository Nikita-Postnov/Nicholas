import ast
import ctypes
import ntpath
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


def isolated_close():
    syntax = ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))
    names = {
        "WINDOW_NAME_ALIASES", "WINDOW_CLOSE_NAME_FORMS",
        "WINDOW_LOCALIZED_TITLES", "WINDOW_PACKAGED_CLASSES", "WINDOW_BROWSER_IMAGES",
    }
    methods = {
        "requested_window_close_target",
        "close_visible_window_command",
        "find_visible_window",
    }
    declarations = []
    for node in syntax.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in names
            for target in node.targets
        ):
            declarations.append(node)
        if isinstance(node, ast.FunctionDef) and node.name in methods:
            declarations.append(node)
    u32 = SimpleNamespace(PostMessageW=Mock(return_value=1))
    namespace = {
        "re": re,
        "ntpath": ntpath,
        "IS_WIN": True,
        "ctypes": SimpleNamespace(
            windll=SimpleNamespace(user32=u32),
            c_void_p=ctypes.c_void_p, c_uint=ctypes.c_uint,
            c_size_t=ctypes.c_size_t, c_ssize_t=ctypes.c_ssize_t,
            c_bool=ctypes.c_bool,
        ),
        "normalize_allowed_programs": lambda programs: programs,
        "available_windows_targets": Mock(return_value=[]),
    }
    module = ast.fix_missing_locations(ast.Module(body=declarations, type_ignores=[]))
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace, u32


class CloseWindowCommandTests(unittest.TestCase):
    def setUp(self):
        self.env, self.user32 = isolated_close()
        self.parse = self.env["requested_window_close_target"]
        self.close = self.env["close_visible_window_command"]

    def test_calculator_direct_and_polite_forms(self):
        for phrase in (
            "Закрой калькулятор.",
            "Николас, закрой калькулятор",
            "Николас, пожалуйста, закрой калькулятор!",
            "Закрой окно калькулятора",
            "Закрыть калькулятор",
        ):
            with self.subTest(phrase=phrase):
                self.assertEqual(self.parse(phrase), "калькулятор")

    def test_aliases_and_arbitrary_application_names(self):
        examples = {
            "Закрой Chrome": "chrome",
            "Закрой окно Хрома": "хром",
            "Закрой блокнот": "блокнот",
            "Закрой окно Telegram": "telegram",
            "Закрой Заметки": "заметки",
            "Закрой окно гугл хрома": "гугл хром",
            "Закрой приложение Choice": "choice",
            "Закрой окно Бухгалтерия предприятия": "бухгалтерия предприятия",
        }
        for text, expected in examples.items():
            with self.subTest(text=text):
                self.assertEqual(self.parse(text), expected)

    def test_does_not_intercept_record_deletion_or_active_window(self):
        for phrase in (
            "Закрой задачу номер два",
            "Закрой мои заметки",
            "Закрой напоминание",
            "Закрой список покупок",
            "Закрой список задач",
            "Закрой списки покупок",
            "Ник, закрой список покупок",
            "Закрой текущую вкладку",
            "Закрой все окна",
            "Закрой окно",
            "Закрой активное окно",
            "Расскажи, как закрыть калькулятор",
            "Закрой калькулятор и открой браузер",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(self.parse(phrase))

    def test_calculator_posts_wm_close_to_matching_window_only(self):
        self.env["available_windows_targets"].return_value = [
            (12, "chrome.exe", "Статья про калькулятор", "C:\\chrome.exe"),
            (34, "applicationframehost.exe", "Калькулятор", "C:\\Windows\\ApplicationFrameHost.exe"),
        ]
        result = self.close("Закрой калькулятор.")
        self.assertIn("Отправил запрос на закрытие", result)
        self.assertIn("Калькулятор", result)
        self.user32.PostMessageW.assert_called_once_with(34, 0x0010, 0, 0)
        self.assertEqual(
            self.user32.PostMessageW.argtypes[0], ctypes.c_void_p
        )

    def test_english_calculator_title_in_windows_store_host(self):
        self.env["available_windows_targets"].return_value = [
            (21, "chrome.exe", "Calculator — web app", r"C:\\Chrome\\chrome.exe", "Chrome_WidgetWin_1"),
            (72, "applicationframehost.exe", "Calculator",
             r"C:\\Windows\\System32\\ApplicationFrameHost.exe", "ApplicationFrameWindow"),
        ]
        result = self.close("Николас, закрой калькулятор.")
        self.assertIn("Calculator", result)
        self.user32.PostMessageW.assert_called_once_with(72, 0x0010, 0, 0)

    def test_calculator_without_readable_process_image(self):
        self.env["available_windows_targets"].return_value = [
            (74, "", "Calculator", "", "ApplicationFrameWindow"),
        ]
        result = self.close("Закрой калькулятор")
        self.assertIn("Calculator", result)
        self.user32.PostMessageW.assert_called_once_with(74, 0x0010, 0, 0)

    def test_localized_calculator_window_with_unknown_executable(self):
        self.env["available_windows_targets"].return_value = [
            (91, "calculatorhost.exe", "Calculator", r"C:\\Apps\\calculatorhost.exe", "CustomWinUI"),
        ]
        result = self.close("Закрой калькулятор")
        self.assertIn("Calculator", result)
        self.user32.PostMessageW.assert_called_once_with(91, 0x0010, 0, 0)

    def test_calculator_modern_app_process(self):
        self.env["available_windows_targets"].return_value = [
            (75, "calculatorapp.exe", "Calculator", r"C:\\Program Files\\WindowsApps\\calc.exe", "WinUIDesktopWin32WindowClass"),
        ]
        self.close("Закрой калькулятор")
        self.user32.PostMessageW.assert_called_once_with(75, 0x0010, 0, 0)

    def test_english_calculator_title_in_browser_is_not_selected(self):
        self.env["available_windows_targets"].return_value = [
            (65, "chrome.exe", "Calculator", r"C:\\Chrome\\chrome.exe", "Chrome_WidgetWin_1"),
        ]
        result = self.close("Закрой калькулятор")
        self.assertIn("Не нашёл", result)
        self.user32.PostMessageW.assert_not_called()

    def test_notes_application_can_close_but_npcore_notes_cannot(self):
        self.env["available_windows_targets"].return_value = [
            (55, "np_notes.exe", "Заметки", "D:\\Apps\\np_notes.exe"),
        ]
        self.close("Закрой Заметки")
        self.user32.PostMessageW.assert_called_once_with(55, 0x0010, 0, 0)
        self.assertIsNone(self.parse("Закрой мои заметки"))

    def test_close_chrome_matches_executable_over_title(self):
        self.env["available_windows_targets"].return_value = [
            (14, "other.exe", "Chrome обзор", "C:\\other.exe"),
            (42, "chrome.exe", "Главная", "C:\\chrome.exe"),
        ]
        self.close("Закрой Chrome")
        self.user32.PostMessageW.assert_called_once_with(42, 0x0010, 0, 0)

    def test_ambiguous_matches_do_not_close_any_window(self):
        self.env["available_windows_targets"].return_value = [
            (21, "excel.exe", "Отчёт 2026", "C:\\excel.exe"),
            (22, "browser.exe", "Отчёт системы", "C:\\browser.exe"),
        ]
        result = self.close("Закрой отчёт")
        self.assertIn("несколько", result)
        self.user32.PostMessageW.assert_not_called()

    def test_missing_target_does_not_touch_windows(self):
        self.env["available_windows_targets"].return_value = []
        result = self.close("Закрой калькулятор")
        self.assertIn("Не нашёл", result)
        self.user32.PostMessageW.assert_not_called()

    def test_os_rejects_close(self):
        self.user32.PostMessageW.return_value = 0
        self.env["available_windows_targets"].return_value = [
            (123, "calc.exe", "Калькулятор", "C:\\Windows\\calc.exe"),
        ]
        result = self.close("Закрой калькулятор")
        self.assertIn("Windows не разрешила", result)

    def test_npcore_and_voice_paths_invoke_local_close(self):
        source = SOURCE.read_text(encoding="utf-8-sig")
        tree = ast.parse(source, filename=str(SOURCE))
        dialog = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == "NPCoreChatDialog")
        handle = next(x for x in dialog.body if isinstance(x, ast.FunctionDef) and x.name == "_handle_pc_command")
        app = next(x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == "NicholasApp")
        wake = next(x for x in app.body if isinstance(x, ast.FunctionDef) and x.name == "_on_wake_detected")
        self.assertIn("close_visible_window_command", ast.unparse(handle))
        self.assertIn("close_visible_window_command", ast.unparse(wake))
        self.assertNotIn("TerminateProcess", ast.unparse(handle) + ast.unparse(wake))


class VerifiedWindowCloseTests(unittest.TestCase):
    def setUp(self):
        source = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
        node = next(item for item in source.body
                    if isinstance(item, ast.FunctionDef)
                    and item.name == "verify_window_close_async")
        self.jobs = []
        self.open = True
        self.messages = []
        self.user32 = SimpleNamespace(
            IsWindow=Mock(side_effect=lambda hwnd: self.open),
            PostMessageW=Mock(return_value=1),
        )
        fake_ctypes = SimpleNamespace(
            windll=SimpleNamespace(user32=self.user32),
            c_void_p=ctypes.c_void_p, c_bool=ctypes.c_bool,
            c_uint=ctypes.c_uint, c_size_t=ctypes.c_size_t,
            c_ssize_t=ctypes.c_ssize_t,
        )
        scope = {
            "IS_WIN": True, "ctypes": fake_ctypes,
            "QTimer": SimpleNamespace(
                singleShot=lambda ms, callback: self.jobs.append((ms, callback))),
        }
        exec(compile(ast.fix_missing_locations(
            ast.Module(body=[node], type_ignores=[])), str(SOURCE), "exec"), scope)
        self.verify = scope["verify_window_close_async"]

    def run_next(self):
        delay, callback = self.jobs.pop(0)
        self.assertEqual(delay, 650)
        callback()

    def test_destroyed_window_confirms_closed_without_retry(self):
        self.verify(42, "Calculator", self.messages.append)
        self.open = False
        self.run_next()
        self.assertEqual(self.messages, ["Закрыл окно «Calculator»."])
        self.user32.PostMessageW.assert_not_called()
        self.assertFalse(self.jobs)

    def test_all_application_windows_retry_sc_close_and_confirm(self):
        for title in ("Calculator", "Блокнот", "Telegram", "VS Code", "Chrome", "1С:Предприятие"):
            with self.subTest(title=title):
                self.setUp()
                self.verify(42, title, self.messages.append)
                self.run_next()
                self.user32.PostMessageW.assert_called_once_with(42, 0x0112, 0xF060, 0)
                self.assertFalse(self.messages)
                self.open = False
                self.run_next()
                self.assertEqual(self.messages, [f"Закрыл окно «{title}»."])

    def test_unclosed_window_reports_failure_after_bounded_checks(self):
        self.verify(42, "Блокнот", self.messages.append)
        while self.jobs:
            self.run_next()
        self.assertEqual(self.user32.PostMessageW.call_count, 1)
        self.assertEqual(self.user32.IsWindow.call_count, 5)
        self.assertIn("всё ещё открыто", self.messages[0])
        self.assertFalse(self.jobs)

    def test_disabled_window_requires_user_confirmation_without_retry(self):
        self.user32.IsWindowEnabled = Mock(return_value=False)
        self.verify(42, "Документ Excel", self.messages.append)
        self.run_next()
        self.user32.PostMessageW.assert_not_called()
        self.assertIn("ожидает подтверждения", self.messages[0])
        self.assertFalse(self.jobs)

    def test_modal_popup_requires_user_confirmation_without_retry(self):
        self.user32.IsWindowEnabled = Mock(return_value=True)
        self.user32.GetLastActivePopup = Mock(return_value=73)
        self.user32.IsWindowVisible = Mock(return_value=True)
        self.verify(42, "Word", self.messages.append)
        self.run_next()
        self.user32.PostMessageW.assert_not_called()
        self.assertIn("несохранённые данные", self.messages[0])
        self.assertFalse(self.jobs)

    def test_hidden_window_reports_tray_instead_of_closed(self):
        self.user32.IsWindowVisible = Mock(return_value=False)
        self.verify(42, "Telegram", self.messages.append)
        while self.jobs:
            self.run_next()
        self.assertIn("продолжать работать в трее", self.messages[0])
        self.assertNotIn("Закрыл окно", self.messages[0])
        self.assertEqual(self.user32.PostMessageW.call_count, 1)

    def test_failed_second_close_reports_windows_refusal(self):
        self.user32.PostMessageW.return_value = 0
        self.verify(42, "Chrome", self.messages.append)
        self.run_next()
        self.assertEqual(len(self.messages), 1)
        self.assertIn("Windows отказала", self.messages[0])
        self.assertFalse(self.jobs)

    def test_no_reporter_does_not_schedule(self):
        self.verify(42, "Calculator", None)
        self.assertFalse(self.jobs)

    def test_all_local_voice_paths_connect_verification(self):
        source = SOURCE.read_text(encoding="utf-8-sig")
        self.assertIn("on_verified=self._report_window_close_result", source)
        self.assertIn("verify_window_close_async(hwnd, title, on_verified)", source)
        self.assertNotIn("TerminateProcess(", source)


if __name__ == "__main__":
    unittest.main()
