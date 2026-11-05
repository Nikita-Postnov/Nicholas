"""Regression for Qt6 mouse coordinates in Nicholas' persistent check menus.

Runs without a GUI, PySide6 or a Windows desktop.
"""
import ast
from pathlib import Path
import types
import unittest


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


class FakeQObject:
    def __init__(self, parent=None):
        self.parent = parent


class FakeQt:
    class MouseButton:
        LeftButton = 1

    class Key:
        Key_Return = 10
        Key_Enter = 11
        Key_Space = 12


class FakeQEvent:
    class Type:
        MouseButtonPress = 1
        MouseButtonRelease = 2
        KeyPress = 3


class FakeAction:
    def __init__(self):
        self.trigger_count = 0

    def isEnabled(self):
        return True

    def isCheckable(self):
        return True

    def menu(self):
        return None

    def trigger(self):
        self.trigger_count += 1


class FakeMenu:
    def __init__(self, action):
        self.action = action
        self.active = None
        self.lookups = []

    def actionAt(self, point):
        self.lookups.append(point)
        return self.action

    def setActiveAction(self, action):
        self.active = action


class FakePosition:
    def toPoint(self):
        return (12, 34)


class FakeMouseEvent:
    def __init__(self, event_type):
        self.event_type = event_type

    def type(self):
        return self.event_type

    def button(self):
        return FakeQt.MouseButton.LeftButton

    def position(self):
        return FakePosition()

    def pos(self):
        raise AssertionError("Deprecated QMouseEvent.pos() must not be called")


def load_filter():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
    cls = next(
        item for item in tree.body
        if isinstance(item, ast.ClassDef) and item.name == "PersistentCheckMenuFilter"
    )
    env = {"QObject": FakeQObject, "QMenu": FakeMenu, "Qt": FakeQt, "QEvent": FakeQEvent}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])),
                 str(SOURCE), "exec"), env)
    return env["PersistentCheckMenuFilter"]


class PersistentCheckMenuPositionTests(unittest.TestCase):
    def test_press_release_still_triggers_one_action(self):
        handler = load_filter()()
        action = FakeAction()
        menu = FakeMenu(action)
        self.assertTrue(handler.eventFilter(menu, FakeMouseEvent(FakeQEvent.Type.MouseButtonPress)))
        self.assertEqual(menu.active, action)
        self.assertTrue(handler.eventFilter(menu, FakeMouseEvent(FakeQEvent.Type.MouseButtonRelease)))
        self.assertEqual(action.trigger_count, 1)
        self.assertEqual(menu.lookups, [(12, 34), (12, 34)])

    def test_release_without_prior_press_triggers_once(self):
        handler = load_filter()()
        action = FakeAction()
        menu = FakeMenu(action)
        self.assertTrue(handler.eventFilter(menu, FakeMouseEvent(FakeQEvent.Type.MouseButtonRelease)))
        self.assertEqual(action.trigger_count, 1)


if __name__ == "__main__":
    unittest.main()
