"""Regression tests: long action labels and nested menu geometries."""
import ast
from pathlib import Path
import unittest


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
METHODS = {n.name: n for n in APP.body if isinstance(n, ast.FunctionDef)}


class FakeAction:
    def __init__(self, text, submenu=None, separator=False):
        self._text, self._submenu, self._separator = text, submenu, separator

    def text(self):
        return self._text

    def menu(self):
        return self._submenu

    def isSeparator(self):
        return self._separator


class FakeMenu:
    def __init__(self, *actions):
        self._actions = actions
        self.minimum = None

    def actions(self):
        return self._actions

    def font(self):
        return object()

    def setMinimumWidth(self, width):
        self.minimum = width


class FakeMetrics:
    def __init__(self, font):
        self.font = font

    def horizontalAdvance(self, text):
        return len(text) * 8


class FakeScreen:
    def __init__(self, width):
        self._width = width

    def availableGeometry(self):
        return self

    def width(self):
        return self._width


class FakeApplication:
    screen = FakeScreen(1200)

    @classmethod
    def screenAt(cls, point):
        return cls.screen

    @classmethod
    def primaryScreen(cls):
        return cls.screen


class MenuOverlapTests(unittest.TestCase):
    def setUp(self):
        method = METHODS["_fit_menu_widths"]
        helper = ast.FunctionDef(
            name=method.name,
            args=method.args,
            body=method.body,
            decorator_list=[],
            returns=method.returns,
            type_comment=None,
            type_params=[],
        ) if hasattr(ast.FunctionDef, "_fields") and "type_params" in ast.FunctionDef._fields else ast.FunctionDef(
            name=method.name,
            args=method.args,
            body=method.body,
            decorator_list=[],
            returns=method.returns,
            type_comment=None,
        )
        namespace = {
            "QMenu": FakeMenu,
            "QFontMetricsF": FakeMetrics,
            "QGuiApplication": FakeApplication,
            "cursor_pos": lambda: None,
        }
        exec(compile(ast.fix_missing_locations(ast.Module(body=[helper], type_ignores=[])),
                     "<menu_widths>", "exec"), namespace)
        self.fit = namespace["_fit_menu_widths"]

    def test_long_checked_action_does_not_extend_beneath_child_menu(self):
        settings = FakeMenu(FakeAction("Поведение", submenu=FakeMenu(
            FakeAction("Комментировать мои программы"),
            FakeAction("Появление при запуске", submenu=FakeMenu(
                FakeAction("Спускается на зонтике"),
            )),
        )))
        root = FakeMenu(FakeAction("Настройки Николаса", settings))
        self.fit(root)
        behavior = settings.actions()[0].menu()
        long_text = len("Комментировать мои программы") * 8
        self.assertGreaterEqual(behavior.minimum, long_text + 96)
        self.assertGreater(behavior.actions()[1].menu().minimum, 0)

    def test_shortcut_gets_extra_space(self):
        menu = FakeMenu(FakeAction("Записать в NPCore…\tCtrl+Alt+N"))
        self.fit(menu)
        self.assertGreater(menu.minimum, (len("Записать в NPCore…") + len("Ctrl+Alt+N")) * 8 + 96)

    def test_width_does_not_exceed_screen(self):
        old = FakeApplication.screen
        try:
            FakeApplication.screen = FakeScreen(400)
            menu = FakeMenu(FakeAction("длинный длинный длинный длинный длинный пункт меню"))
            self.fit(menu)
            self.assertEqual(menu.minimum, 376)
        finally:
            FakeApplication.screen = old

    def test_entrance_submenu_is_sibling_of_behavior_not_nested(self):
        menu = ast.unparse(METHODS["build_menu"])
        self.assertIn("behavior = settings.addMenu('Поведение')", menu)
        self.assertIn("ent = settings.addMenu('Появление при запуске')", menu)
        self.assertNotIn("ent = behavior.addMenu(", menu)
        self.assertIn("a.triggered.connect(lambda _c=False, k=key: self._set('entrance', k))", menu)
        self.assertIn("g4 = QActionGroup(ent)", menu)
        self.assertIn("self._fit_menu_widths(m)", menu)
        self.assertIn("m.setMinimumWidth(0)", menu)


if __name__ == "__main__":
    unittest.main()
