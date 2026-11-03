"""Win32 regression tests for Nicholas speech-bubble Z-order without a GUI."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))


class NativeFunction:
    def __init__(self, handler):
        self.handler = handler
        self.argtypes = None
        self.restype = None

    def __call__(self, *args):
        return self.handler(*args)


class DWORD:
    def __init__(self, value=0):
        self.value = value


class FakeUser32:
    def __init__(self, foreground=303, foreground_pid=2000, foreground_style=0):
        self.foreground = foreground
        self.foreground_pid = foreground_pid
        self.foreground_style = foreground_style
        self.positions = []
        self.SetWindowPos = NativeFunction(self._set_position)
        self.GetForegroundWindow = NativeFunction(lambda: self.foreground)
        self.GetWindowThreadProcessId = NativeFunction(self._process_id)
        self.GetWindowLongW = NativeFunction(lambda hwnd, index: self.foreground_style)

    def _set_position(self, hwnd, after, x, y, width, height, flags):
        self.positions.append((hwnd, after, flags))
        return 1

    def _process_id(self, hwnd, pid):
        pid.value = self.foreground_pid
        return 1


class FakePet:
    def __init__(self, on_top):
        self.st = {"always_on_top": on_top}

    def winId(self):
        return 101


class FakeBubble:
    def __init__(self, pet):
        self.pet = pet
        self._last_layer_check_at = 0.0

    def winId(self):
        return 202


def load_method(native, windows=True):
    bubble = next(
        node for node in TREE.body
        if isinstance(node, ast.ClassDef) and node.name == "BubbleWin"
    )
    method = next(
        node for node in bubble.body
        if isinstance(node, ast.FunctionDef) and node.name == "_keep_behind_foreground"
    )
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    types = SimpleNamespace(BOOL=int, DWORD=DWORD)
    fake_ctypes = SimpleNamespace(
        windll=SimpleNamespace(user32=native),
        c_void_p=int,
        c_int=int,
        c_uint=int,
        c_long=int,
        wintypes=types,
        POINTER=lambda typ: typ,
        byref=lambda item: item,
    )
    scope = {
        "IS_WIN": windows,
        "ctypes": fake_ctypes,
        "os": SimpleNamespace(getpid=lambda: 1000),
        "time": SimpleNamespace(monotonic=lambda: 4.0),
        "log": SimpleNamespace(warning=lambda *args, **kwargs: None, debug=lambda *args, **kwargs: None),
    }
    exec(compile(module, "Nicholas.py", "exec"), scope)
    return scope["_keep_behind_foreground"]


class WindowPairZOrderTests(unittest.TestCase):
    def run_case(self, on_top=False, **kwargs):
        native = FakeUser32(**kwargs)
        bubble = FakeBubble(FakePet(on_top))
        load_method(native)(bubble)
        self.assertEqual(bubble._last_layer_check_at, 4.0)
        return native.positions

    def test_non_topmost_moves_owner_and_bubble_below_foreground(self):
        positions = self.run_case(foreground=303, foreground_pid=2000)
        self.assertEqual([(hwnd, after) for hwnd, after, _ in positions],
                         [(101, -2), (202, -2), (101, 303), (202, 303)])
        self.assertTrue(all(flags == 0x0013 for _, _, flags in positions))

    def test_topmost_mode_only_promotes_speech_and_does_not_demote_character(self):
        positions = self.run_case(on_top=True)
        self.assertEqual(positions, [(202, -1, 0x0213)])

    def test_own_dialogs_and_context_menus_are_not_reordered_beneath_foreground(self):
        positions = self.run_case(foreground=404, foreground_pid=1000)
        self.assertEqual([(hwnd, after) for hwnd, after, _ in positions],
                         [(101, -2), (202, -2)])

    def test_character_as_foreground_is_not_moved_behind_itself(self):
        positions = self.run_case(foreground=101)
        self.assertEqual([(hwnd, after) for hwnd, after, _ in positions],
                         [(101, -2), (202, -2)])

    def test_topmost_external_foreground_does_not_promote_non_topmost_nicholas(self):
        positions = self.run_case(foreground=303, foreground_style=0x00000008)
        self.assertEqual([(hwnd, after) for hwnd, after, _ in positions],
                         [(101, -2), (202, -2)])

    def test_no_foreground_only_removes_topmost(self):
        positions = self.run_case(foreground=None)
        self.assertEqual([(hwnd, after) for hwnd, after, _ in positions],
                         [(101, -2), (202, -2)])

    def test_non_windows_does_not_touch_win32(self):
        native = FakeUser32()
        bubble = FakeBubble(FakePet(False))
        load_method(native, windows=False)(bubble)
        self.assertEqual(native.positions, [])


if __name__ == "__main__":
    unittest.main()
