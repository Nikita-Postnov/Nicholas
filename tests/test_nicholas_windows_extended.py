"""Window and multimedia commands use only explicitly allowed WinAPI actions."""
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import unittest

TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))
FUNCTIONS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
VALUES = {t.id: n.value for n in TREE.body if isinstance(n, ast.Assign)
          for t in n.targets if isinstance(t, ast.Name)}


class WindowCommandTests(unittest.TestCase):
    def setUp(self):
        self.ns = {
            "WINDOWS_PC_PHRASES": ast.literal_eval(VALUES["WINDOWS_PC_PHRASES"]),
            "WINDOWS_PC_TITLES": ast.literal_eval(VALUES["WINDOWS_PC_TITLES"]),
            "WINDOWS_FOCUS_APPS": {
                "focus_browser": frozenset(("chrome.exe", "firefox.exe", "msedge.exe")),
                "focus_code": frozenset(("code.exe",)),
            },
        }
        for name in ("parse_windows_pc_command", "select_windows_target"):
            exec(compile(ast.fix_missing_locations(ast.Module(
                body=[FUNCTIONS[name]], type_ignores=[])), "<windows-control-test>", "exec"), self.ns)
        import re
        self.ns["re"] = re

    def test_explicit_phrases_and_wake_name(self):
        expect = {
            "Николас, сверни активное окно": "window_minimize",
            "разверни текущее окно": "window_maximize",
            "восстанови окно": "window_restore",
            "переключись на браузер": "focus_browser",
            "Николас, переключись на VS Code": "focus_code",
            "Поставь воспроизведение на паузу": "media_play_pause",
            "следующий трек": "media_next",
            "предыдущая песня": "media_previous",
        }
        for phrase, action in expect.items():
            with self.subTest(phrase=phrase):
                self.assertEqual(self.ns["parse_windows_pc_command"](phrase), action)

    def test_no_composite_or_destructive_or_arbitrary_process_actions(self):
        for phrase in ("закрой все окна", "убей процесс", "запусти cmd.exe",
                       "переключись на powershell", "сверни окно и удали файлы",
                       "открой программу из C:\\Temp\\evil.exe",
                       "заверши процесс браузера"):
            self.assertIsNone(self.ns["parse_windows_pc_command"](phrase))

    def test_target_selection_filters_real_process_not_forged_title(self):
        select = self.ns["select_windows_target"]
        available = [
            (11, "notepad.exe", "Google Chrome — поддельное название"),
            (12, "code.exe", "Visual Studio Code"),
            (13, "chrome.exe", "Новая вкладка"),
            (14, "chrome.exe", "Другое окно браузера"),
        ]
        self.assertEqual(select(available, "focus_browser"), 13)
        self.assertEqual(select(available, "focus_code"), 12)
        self.assertEqual(select(available, "window_minimize"), 11)
        self.assertIsNone(select([(11, "notepad.exe", "Chrome")], "focus_browser"))
        self.assertIsNone(select([(False, "chrome.exe", "Chrome")], "focus_browser"))
        self.assertIsNone(select([(9, "chrome.exe", "")], "focus_browser"))

    def _executor(self, *, hwnd=None, focus_allowed=True):
        user32 = SimpleNamespace(
            keybd_event=Mock(), ShowWindow=Mock(), IsIconic=Mock(return_value=False),
            SetForegroundWindow=Mock(return_value=focus_allowed))
        available = Mock(return_value=([(42, "chrome.exe", "Browser")] if hwnd else []))
        shell = Mock(side_effect=AssertionError("subprocess must not be called"))
        ns = dict(self.ns)
        ns.update({
            "IS_WIN": True, "subprocess": SimpleNamespace(run=shell, Popen=shell),
            "available_windows_targets": available,
            "bring_window_to_foreground": lambda hwnd: user32.SetForegroundWindow(hwnd),
            "builtin_window_matches": lambda action, item: False,
            "ctypes": SimpleNamespace(windll=SimpleNamespace(user32=user32)),
            "os": SimpleNamespace(startfile=Mock(side_effect=AssertionError("no shells"))),
            "CREATE_NO_WINDOW": 0x08000000,
        })
        exec(compile(ast.fix_missing_locations(ast.Module(
            body=[FUNCTIONS["execute_windows_pc_command"]], type_ignores=[])),
            "<windows-executor-test>", "exec"), ns)
        return ns["execute_windows_pc_command"], user32, available, shell

    def test_media_actions_send_only_fixed_virtual_key_codes(self):
        run, user, available, shell = self._executor()
        run("media_play_pause")
        run("media_next")
        run("media_previous")
        keys = [args.args[0] for args in user.keybd_event.call_args_list]
        self.assertEqual(keys, [0xB3, 0xB3, 0xB0, 0xB0, 0xB1, 0xB1])
        available.assert_not_called()
        shell.assert_not_called()

    def test_window_actions_target_existing_external_window(self):
        run, user, available, shell = self._executor(hwnd=True)
        run("window_minimize")
        run("window_maximize")
        run("window_restore")
        run("focus_browser")
        self.assertEqual([call.args for call in user.ShowWindow.call_args_list],
                         [(42, 6), (42, 3), (42, 9)])
        user.SetForegroundWindow.assert_called_once_with(42)
        shell.assert_not_called()

    def test_no_window_does_not_perform_any_action(self):
        run, user, _, shell = self._executor()
        with self.assertRaisesRegex(RuntimeError, "Не нашёл"):
            run("focus_browser")
        user.ShowWindow.assert_not_called()
        user.SetForegroundWindow.assert_not_called()
        shell.assert_not_called()

    def test_failed_windows_focus_is_reported_without_fallback_execution(self):
        run, user, _, shell = self._executor(hwnd=True, focus_allowed=False)
        with self.assertRaises(OSError):
            run("focus_browser")
        shell.assert_not_called()


if __name__ == "__main__":
    unittest.main()
