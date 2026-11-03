"""Регрессия: реплики Николаса не должны иметь независимый Z-порядок Windows."""
import ast
from enum import IntFlag
from pathlib import Path
from types import SimpleNamespace
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))


def method(class_name, method_name):
    target = next(
        item for item in TREE.body
        if isinstance(item, ast.ClassDef) and item.name == class_name
    )
    return next(
        item for item in target.body
        if isinstance(item, ast.FunctionDef) and item.name == method_name
    )


class FakeFlags(IntFlag):
    FramelessWindowHint = 1
    Tool = 2
    WindowDoesNotAcceptFocus = 4
    NoDropShadowWindowHint = 8
    WindowStaysOnTopHint = 16


class FakeQt:
    WindowType = FakeFlags
    WidgetAttribute = SimpleNamespace(
        WA_TranslucentBackground=1, WA_ShowWithoutActivating=2
    )
    AlignmentFlag = SimpleNamespace(AlignCenter=SimpleNamespace(value=1))
    TextFlag = SimpleNamespace(TextWordWrap=SimpleNamespace(value=2))


class FakeWidget:
    def __init__(self, parent, flags):
        self.qt_parent = parent
        self.qt_flags = flags
        self.qt_attributes = set()

    def setAttribute(self, attribute):
        self.qt_attributes.add(attribute)


class Dummy:
    def __init__(self, *args):
        pass


def bubble_class():
    constructor = method("BubbleWin", "__init__")
    cls = ast.ClassDef(
        name="BubbleWin",
        bases=[ast.Name(id="QWidget", ctx=ast.Load())],
        keywords=[],
        body=[constructor],
        decorator_list=[],
    )
    parsed = ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[]))
    namespace = {
        "QWidget": FakeWidget,
        "Qt": FakeQt,
        "QRectF": Dummy,
        "QPointF": Dummy,
        "QFont": Dummy,
    }
    exec(compile(parsed, str(SOURCE), "exec"), namespace)
    return namespace["BubbleWin"]


class BubbleOwnerTests(unittest.TestCase):
    def test_when_disabled_bubble_is_owned_tool_not_independent_window(self):
        pet = SimpleNamespace(st={"always_on_top": False})
        bubble = bubble_class()(pet)

        self.assertIs(bubble.qt_parent, pet)
        self.assertTrue(bubble.qt_flags & FakeFlags.Tool)
        self.assertTrue(bubble.qt_flags & FakeFlags.WindowDoesNotAcceptFocus)
        self.assertFalse(bubble.qt_flags & FakeFlags.WindowStaysOnTopHint)
        self.assertIn(FakeQt.WidgetAttribute.WA_ShowWithoutActivating, bubble.qt_attributes)
        self.assertIs(bubble.pet, pet)

    def test_when_enabled_bubble_keeps_its_owner_and_topmost_flag(self):
        pet = SimpleNamespace(st={"always_on_top": True})
        bubble = bubble_class()(pet)

        self.assertIs(bubble.qt_parent, pet)
        self.assertTrue(bubble.qt_flags & FakeFlags.Tool)
        self.assertTrue(bubble.qt_flags & FakeFlags.WindowStaysOnTopHint)

    def test_click_through_recreation_rechecks_bubble_layer(self):
        tree = ast.unparse(method("NicholasApp", "_apply_click_through"))
        self.assertIn("pet.show()", tree)
        self.assertIn("if pet.bubble_win.isVisible():", tree)
        self.assertIn("pet.bubble_win._keep_behind_foreground()", tree)
        self.assertIn("self.state.get('always_on_top', True)", tree)

    def test_layer_toggle_still_handles_bubble_and_native_notopmost(self):
        tree = ast.unparse(method("NicholasApp", "_apply_window_layer"))
        self.assertIn("self.pet.bubble_win", tree)
        self.assertIn("ctypes.c_void_p(-2)", tree)
        self.assertIn("self.pet.bubble_win._keep_behind_foreground()", tree)


if __name__ == "__main__":
    unittest.main()
