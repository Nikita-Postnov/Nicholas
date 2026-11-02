"""Проверка слоя контекстного меню Николаса относительно окна персонажа."""
import ast
import copy
import pathlib
import types
import unittest


SOURCE = (pathlib.Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
APP = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
           and node.name == "NicholasApp")
PET = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
           and node.name == "Pet")


def load_method(cls, method_name, namespace):
    source = next(node for node in cls.body
                  if isinstance(node, ast.FunctionDef) and node.name == method_name)
    standalone = copy.deepcopy(source)
    standalone.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[standalone], type_ignores=[]))
    exec(compile(module, "<nicholas-menu-layer>", "exec"), namespace)
    return namespace[method_name]


class FakeSignal:
    def __init__(self):
        self.callbacks = []

    def connect(self, callback):
        self.callbacks.append(callback)

    def emit(self):
        for callback in list(self.callbacks):
            callback()


class FakeMenu:
    def __init__(self, *children):
        self.children = children
        self.flags = []
        self.properties = {}
        self.aboutToShow = FakeSignal()
        self.visible = False

    def setWindowFlag(self, flag, value):
        self.flags.append((flag, value))

    def property(self, key):
        return self.properties.get(key)

    def setProperty(self, key, value):
        self.properties[key] = value

    def actions(self):
        return [types.SimpleNamespace(menu=lambda c=child: c) for child in self.children]

    def isVisible(self):
        return self.visible


class FakeQt:
    class WindowType:
        WindowStaysOnTopHint = "window-topmost"


class FakeTimer:
    scheduled = []

    @classmethod
    def singleShot(cls, delay, callback):
        cls.scheduled.append((delay, callback))


class MenuLayerTests(unittest.TestCase):
    def setUp(self):
        FakeTimer.scheduled = []
        self.namespace = {"Qt": FakeQt, "QTimer": FakeTimer, "QMenu": FakeMenu}
        self.prepare = load_method(APP, "_prepare_context_menu_layer", self.namespace)
        self.keep_topmost = load_method(PET, "_keep_on_top",
                                        {"IS_WIN": True, "ctypes": types.SimpleNamespace()})

    def test_parent_and_all_nested_submenus_are_topmost(self):
        third = FakeMenu()
        second = FakeMenu(third)
        root = FakeMenu(second)
        promoted = []
        app = types.SimpleNamespace(_promote_context_menu=promoted.append, state={"always_on_top": True})

        self.prepare(app, root)

        for menu in (root, second, third):
            self.assertIn(("window-topmost", True), menu.flags)
            self.assertEqual(len(menu.aboutToShow.callbacks), 1)
            menu.visible = True
            menu.aboutToShow.emit()
        self.assertEqual(len(FakeTimer.scheduled), 3)
        for delay, callback in FakeTimer.scheduled:
            self.assertEqual(delay, 0)
            callback()
        self.assertEqual(promoted, [root, second, third])

    def test_rebuilding_tray_menu_does_not_duplicate_popup_hooks(self):
        root = FakeMenu(FakeMenu())
        app = types.SimpleNamespace(_promote_context_menu=lambda menu: None, state={"always_on_top": True})

        self.prepare(app, root)
        self.prepare(app, root)
        self.assertEqual(len(root.aboutToShow.callbacks), 1)

    def test_character_is_not_restacked_over_tray_menu(self):
        context = FakeMenu()
        tray = FakeMenu()
        tray.visible = True
        pet = types.SimpleNamespace(st={"always_on_top": True}, 
            menu_open=False, active_menu=context, parent_app=types.SimpleNamespace(tray_menu=tray))
        self.keep_topmost(pet)

    def test_character_is_not_restacked_over_own_context_menu(self):
        context = FakeMenu()
        context.visible = True
        pet = types.SimpleNamespace(st={"always_on_top": True}, 
            menu_open=True, active_menu=context, parent_app=types.SimpleNamespace(tray_menu=None))
        self.keep_topmost(pet)

    def test_native_popup_promotion_uses_topmost_without_activation(self):
        code = ast.unparse(next(node for node in APP.body if isinstance(node, ast.FunctionDef)
                                and node.name == "_promote_context_menu"))
        self.assertIn("SetWindowPos", code)
        self.assertIn("int(menu.winId())", code)
        self.assertIn("-1", code)
        self.assertIn("not menu.isVisible()", code)

    def test_menu_builder_configures_layer_without_removing_width_fix(self):
        code = ast.unparse(next(node for node in APP.body if isinstance(node, ast.FunctionDef)
                                and node.name == "build_menu"))
        self.assertIn("self._fit_menu_widths(m)", code)
        self.assertIn("self._prepare_context_menu_layer(m)", code)
        self.assertIn("self._install_persistent_menu_filter(m)", code)


if __name__ == "__main__":
    unittest.main()
