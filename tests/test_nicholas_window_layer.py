"""Проверки сохранённого переключателя окон Николаса и монологов."""
import ast
from pathlib import Path
import unittest

TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))


def method(cls, name):
    obj = next(x for x in TREE.body if isinstance(x, ast.ClassDef) and x.name == cls)
    return ast.unparse(next(x for x in obj.body if isinstance(x, ast.FunctionDef) and x.name == name))


class WindowLayerTests(unittest.TestCase):
    def test_default_stays_on_top_to_preserve_previous_behavior(self):
        settings = ast.unparse(next(x for x in TREE.body if isinstance(x, ast.Assign)
                                    and any(isinstance(t, ast.Name) and t.id == "DEFAULT_STATE"
                                            for t in x.targets)))
        self.assertIn("'always_on_top': True", settings)

    def test_tray_setting_is_checkable_and_persisted(self):
        code = method("NicholasApp", "build_menu")
        self.assertIn("Поверх всех окон (Николас и его окна)", code)
        self.assertIn("on_top.setCheckable(True)", code)
        self.assertIn("on_top.toggled.connect(self._toggle_always_on_top)", code)
        code = method("NicholasApp", "_toggle_always_on_top")
        self.assertIn("save_state(self.state)", code)
        self.assertIn("self._apply_window_layer(enabled)", code)

    def test_character_and_monologues_keep_same_layer(self):
        pet = method("Pet", "__init__")
        bubble = method("BubbleWin", "__init__")
        self.assertIn("state.get('always_on_top', True)", pet)
        self.assertIn("pet.st.get('always_on_top', True)", bubble)
        self.assertIn("if not self.st.get('always_on_top', True):", method("Pet", "_keep_on_top"))
        self.assertIn("self.pet.st.get('always_on_top', True)", method("BubbleWin", "_keep_behind_foreground"))
        self.assertIn("self.pet.bubble_win", method("NicholasApp", "_apply_window_layer"))

    def test_bubble_is_demotion_synchronized_while_visible(self):
        code = method("BubbleWin", "sync")
        self.assertIn("not self.pet.st.get('always_on_top', True)", code)
        self.assertIn("self._keep_behind_foreground()", code)
        self.assertIn("self._last_layer_check_at", code)
        self.assertIn("time.monotonic()", code)

    def test_switching_off_explicitly_removes_native_topmost(self):
        code = method("NicholasApp", "_apply_window_layer")
        self.assertIn("not enabled", code)
        self.assertIn("ctypes.windll.user32.SetWindowPos", code)
        self.assertIn("ctypes.c_void_p(-2)", code)
        self.assertIn("self.pet.bubble_win", code)
        self.assertIn("self.pet.bubble_win._keep_behind_foreground()", code)

    def test_new_dialogs_follow_preference(self):
        code = method("NicholasWindowLayerFilter", "eventFilter")
        self.assertIn("isinstance(widget, QDialog)", code)
        self.assertIn("QEvent.Type.Polish", code)
        self.assertIn("always_on_top", code)
        code = method("NicholasApp", "__init__")
        self.assertIn("installEventFilter(self._window_layer_filter)", code)

    def test_clickthrough_toggle_respects_layer(self):
        code = method("NicholasApp", "_apply_click_through")
        self.assertIn("self.state.get('always_on_top', True)", code)

    def test_context_menu_and_submenus_do_not_force_top_when_disabled(self):
        menu = method("NicholasApp", "_prepare_context_menu_layer")
        self.assertIn("self.state.get('always_on_top', True)", menu)
        promote = method("NicholasApp", "_promote_context_menu")
        self.assertIn("menu.windowFlags()", promote)


if __name__ == "__main__":
    unittest.main()
