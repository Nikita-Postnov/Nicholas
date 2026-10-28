import ast
import unittest
from pathlib import Path

source = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
tree = ast.parse(source)
node = next(n for n in tree.body if isinstance(n, ast.ClassDef)
            and n.name == "PersistentCheckMenuFilter")


class QObject:
    def __init__(self, parent=None):
        pass


class QMenu:
    def __init__(self, action):
        self.action = action
        self.active = None

    def actionAt(self, position):
        return self.action if position == 1 else None

    def setActiveAction(self, action):
        self.active = action

    def activeAction(self):
        return self.active


class QEvent:
    class Type:
        MouseButtonPress = 1
        MouseButtonRelease = 2
        KeyPress = 3


class Qt:
    class MouseButton:
        LeftButton = 1

    class Key:
        Key_Return = 2
        Key_Enter = 3
        Key_Space = 4


class FakeAction:
    def __init__(self):
        self.checked = False
        self.calls = 0

    def isEnabled(self):
        return True

    def isCheckable(self):
        return True

    def menu(self):
        return None

    def trigger(self):
        self.checked = not self.checked
        self.calls += 1


class FakeEvent:
    def __init__(self, kind, pos=1):
        self.kind = kind
        self.position = pos

    def type(self):
        return self.kind

    def button(self):
        return Qt.MouseButton.LeftButton

    def pos(self):
        return self.position


ns = {"QObject": QObject, "QMenu": QMenu, "QEvent": QEvent, "Qt": Qt}
exec(compile(ast.Module(body=[node], type_ignores=[]), "Nicholas.py", "exec"), ns)


class MenuClickBehaviorTests(unittest.TestCase):
    def test_sequential_clicks_are_handled_without_default_menu_handler(self):
        action = FakeAction()
        menu = QMenu(action)
        menu_filter = ns["PersistentCheckMenuFilter"]()
        for _ in range(2):
            self.assertTrue(menu_filter.eventFilter(menu, FakeEvent(QEvent.Type.MouseButtonPress)))
            self.assertTrue(menu_filter.eventFilter(menu, FakeEvent(QEvent.Type.MouseButtonRelease)))
        self.assertEqual(action.calls, 2)
        self.assertFalse(action.checked)

    def test_drag_off_item_cancels_without_default_menu_handler(self):
        action = FakeAction()
        menu = QMenu(action)
        menu_filter = ns["PersistentCheckMenuFilter"]()
        self.assertTrue(menu_filter.eventFilter(menu, FakeEvent(QEvent.Type.MouseButtonPress)))
        self.assertTrue(menu_filter.eventFilter(menu, FakeEvent(QEvent.Type.MouseButtonRelease, pos=0)))
        self.assertEqual(action.calls, 0)

    def test_regular_action_is_not_intercepted(self):
        action = FakeAction()
        action.isCheckable = lambda: False
        menu = QMenu(action)
        menu_filter = ns["PersistentCheckMenuFilter"]()
        self.assertFalse(menu_filter.eventFilter(menu, FakeEvent(QEvent.Type.MouseButtonPress)))
        self.assertFalse(menu_filter.eventFilter(menu, FakeEvent(QEvent.Type.MouseButtonRelease)))


if __name__ == "__main__":
    unittest.main()
