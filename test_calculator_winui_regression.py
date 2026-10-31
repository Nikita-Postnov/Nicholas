import ast
import ctypes
import ntpath
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def definitions(function_names=(), assignment_names=()):
    selected = []
    for node in TREE.body:
        if isinstance(node, ast.FunctionDef) and node.name in function_names:
            selected.append(node)
        elif isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in assignment_names
            for target in node.targets
        ):
            selected.append(node)
    return compile(ast.fix_missing_locations(ast.Module(body=selected, type_ignores=[])),
                   str(SOURCE), "exec")


class CalculatorWindowsRegressionTests(unittest.TestCase):
    def test_natural_transcription_variant_stays_a_single_safe_command(self):
        scope = {"re": re}
        exec(definitions(
            ("parse_windows_pc_command",),
            ("WINDOWS_PC_PHRASES",),
        ), scope)
        parser = scope["parse_windows_pc_command"]
        self.assertEqual(parser("Открою калькулятор"), "calculator")
        self.assertEqual(parser("Николас, открою калькулятор"), "calculator")
        for phrase in ("Не открою калькулятор", "Открою калькулятор и выключу ПК",
                       "Открою калькулятор и удалю файлы"):
            self.assertIsNone(parser(phrase))

    def test_builtin_calculator_focus_supports_packaged_windows_not_browser(self):
        scope = {}
        exec(definitions(
            ("builtin_window_matches",),
            ("WINDOW_BROWSER_IMAGES", "WINDOW_PACKAGED_CLASSES"),
        ), scope)
        match = scope["builtin_window_matches"]
        self.assertTrue(match("calculator", (41, "calculatorapp.exe", "Calculator")))
        self.assertTrue(match("calculator", (42, "applicationframehost.exe", "Calculator",
                                              "", "ApplicationFrameWindow")))
        self.assertTrue(match("calculator", (43, "", "Calculator", "",
                                              "WinUIDesktopWin32WindowClass")))
        self.assertFalse(match("calculator", (44, "chrome.exe", "Calculator", "",
                                               "Chrome_WidgetWin_1")))
        self.assertFalse(match("calculator", (45, "evil.exe", "Calculator")))

    def test_five_field_window_candidates_allow_portable_program_focus(self):
        owner = next(node for node in TREE.body
                     if isinstance(node, ast.ClassDef) and node.name == "NicholasApp")
        focus = next(node for node in owner.body
                     if isinstance(node, ast.FunctionDef) and node.name == "_focus_after_launch")
        callbacks = []
        scope = {"ntpath": ntpath}
        exec(compile(ast.Module(body=[focus], type_ignores=[]), str(SOURCE), "exec"), scope)
        app = SimpleNamespace(_focus_window_when_ready=lambda predicate: callbacks.append(predicate))
        scope["_focus_after_launch"](app, {"path": r"C:\\Apps\\tool.exe"})
        self.assertEqual(len(callbacks), 1)
        self.assertTrue(callbacks[0]((51, "tool.exe", "Tool", r"C:\\Apps\\tool.exe",
                                      "WinUIDesktopWin32WindowClass")))
        self.assertFalse(callbacks[0]((52, "tool.exe", "Tool", r"C:\\Other\\tool.exe",
                                       "WinUIDesktopWin32WindowClass")))

    def test_enum_includes_toolwindow_style_for_packaged_calculator_only(self):
        user = SimpleNamespace()
        kernel = SimpleNamespace()
        callback = None
        user.EnumWindows = Mock(side_effect=lambda cb, _: bool(cb(61, None)))
        user.IsWindowVisible = Mock(return_value=True)
        user.GetWindowLongW = Mock(return_value=0x80)
        user.GetWindowTextLengthW = Mock(return_value=len("Calculator"))
        user.GetWindowTextW = Mock(side_effect=lambda hwnd, out, size:
                                   setattr(out, "value", "Calculator") or len("Calculator"))
        user.GetClassNameW = Mock(side_effect=lambda hwnd, out, size:
                                   setattr(out, "value", "WinUIDesktopWin32WindowClass") or 1)
        user.GetWindowThreadProcessId = Mock(side_effect=lambda hwnd, pid:
                                              setattr(pid._obj, "value", 123) or 1)
        user.FindWindowW = Mock(return_value=0)
        kernel.OpenProcess = Mock(return_value=0)
        kernel.QueryFullProcessImageNameW = Mock(return_value=False)
        kernel.CloseHandle = Mock()
        fake_ctypes = SimpleNamespace(
            windll=SimpleNamespace(user32=user, kernel32=kernel),
            WINFUNCTYPE=ctypes.CFUNCTYPE,
            c_bool=ctypes.c_bool, c_void_p=ctypes.c_void_p,
            c_uint32=ctypes.c_uint32, c_int=ctypes.c_int,
            c_long=ctypes.c_long, c_wchar_p=ctypes.c_wchar_p,
            POINTER=ctypes.POINTER, byref=ctypes.byref,
            create_unicode_buffer=ctypes.create_unicode_buffer,
        )
        scope = {
            "ctypes": fake_ctypes,
            "os": SimpleNamespace(getpid=lambda: 222),
            "ntpath": ntpath,
        }
        exec(definitions(("available_windows_targets",), ("WINDOW_PACKAGED_CLASSES",)), scope)
        targets = scope["available_windows_targets"]()
        self.assertEqual(len(targets), 1)
        self.assertEqual(targets[0][0], 61)
        self.assertEqual(targets[0][2], "Calculator")
        user.GetClassNameW = Mock(side_effect=lambda hwnd, out, size:
                                   setattr(out, "value", "Chrome_WidgetWin_1") or 1)
        self.assertEqual(scope["available_windows_targets"](), [])

    def test_find_window_does_not_choose_browser_with_localized_title(self):
        scope = {"re": re, "ntpath": ntpath,
                 "normalize_allowed_programs": lambda _: []}
        exec(definitions(
            ("find_visible_window",),
            ("WINDOW_LOCALIZED_TITLES", "WINDOW_NAME_ALIASES",
             "WINDOW_PACKAGED_CLASSES", "WINDOW_BROWSER_IMAGES"),
        ), scope)
        find = scope["find_visible_window"]
        browser = (71, "chrome.exe", "Калькулятор", r"C:\\Chrome\\chrome.exe", "Chrome_WidgetWin_1")
        self.assertIsNone(find("калькулятор", [browser])[0])
        unknown_browser = (72, "", "Calculator", "", "Chrome_WidgetWin_1")
        self.assertIsNone(find("калькулятор", [unknown_browser])[0])
        window = (73, "", "Calculator", "", "WinUIDesktopWin32WindowClass")
        self.assertEqual(find("калькулятор", [browser, window])[0], 73)


if __name__ == "__main__":
    unittest.main()
