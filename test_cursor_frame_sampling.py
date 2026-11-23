"""Nicholas: a shared cursor snapshot per visible animation frame.

No PySide6/Windows dependency: the real methods are extracted from Nicholas.py
through AST, with only their OS/Qt boundaries replaced by test doubles.
"""
import ast
import ctypes
import types
import unittest
from pathlib import Path
from unittest.mock import Mock


TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))


class Point:
    def __init__(self, x, y):
        self._x, self._y = x, y

    def x(self):
        return self._x

    def y(self):
        return self._y


def method(cls_name, method_name, env):
    cls = next(n for n in TREE.body
               if isinstance(n, ast.ClassDef) and n.name == cls_name)
    fn = next(n for n in cls.body
              if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
              and n.name == method_name)
    scope = {"QPoint": Point, **env}
    exec(compile(ast.Module(body=[fn], type_ignores=[]),
                 "Nicholas.py", "exec"), scope)
    return scope[method_name]


def fake_pet(point, visible=True, dragging=False, airborne=False):
    counter = Mock(return_value=point)
    env = {"cursor_pos": counter,
           "time": types.SimpleNamespace(monotonic=lambda: 10.0,
                                          perf_counter=lambda: 20.0),
           "nicholas_frame_interval": Mock(return_value=66)}
    tick = method("Pet", "_frame", env)
    bubble = types.SimpleNamespace(
        isVisible=Mock(return_value=False),
        cursor_over_content=Mock(return_value=False),
        hide=Mock())
    timer = types.SimpleNamespace(interval=Mock(return_value=33),
                                  setInterval=Mock())
    pet = types.SimpleNamespace(
        _frame_timings=types.SimpleNamespace(remaining=0, record=Mock()),
        _last=9.98,
        isVisible=Mock(return_value=visible),
        bubble_win=bubble,
        frame=timer,
        _poll_ctrl_drag=Mock(),
        _hover_body=Mock(return_value=False),
        _act=Mock(),
        _check_chase=Mock(),
        _check_cursor_social=Mock(),
        _face=Mock(),
        _fade=Mock(),
        _place=Mock(),
        update=Mock(),
        _sync_bubble=Mock(),
        _swing=Mock(),
        _fall=Mock(),
        dragging=dragging,
        airborne=airborne,
        activity="idle",
        st={"resource_saver": True},
        moving=False,
        _turn=None,
        _lap_anim=None,
        _seat_k=0.0,
        bubble=None,
    )
    return tick, pet, counter


class SharedCursorFrameTests(unittest.TestCase):
    def test_visible_frame_reads_once_and_passes_exact_snapshot(self):
        point = Point(521, 314)
        tick, pet, counter = fake_pet(point)
        tick(pet)
        counter.assert_called_once_with()
        pet.bubble_win.cursor_over_content.assert_called_once_with(point)
        pet._poll_ctrl_drag.assert_called_once_with(point)
        pet._hover_body.assert_called_once_with(point)
        pet._act.assert_called_once()
        dt_value, now_value, cursor_value = pet._act.call_args.args
        self.assertAlmostEqual(dt_value, 0.02)
        self.assertEqual(now_value, 10.0)
        self.assertIs(cursor_value, point)
        pet._check_chase.assert_called_once_with(10.0, point)
        pet._check_cursor_social.assert_called_once_with(10.0, point)
        pet._face.assert_called_once_with(10.0, point)
        pet._fade.assert_called_once()
        fade_dt, fade_cursor = pet._fade.call_args.args
        self.assertAlmostEqual(fade_dt, dt_value)
        self.assertIs(fade_cursor, point)
        pet._sync_bubble.assert_called_once_with(10.0)
        pet.update.assert_called_once()
        pet.frame.setInterval.assert_called_once_with(66)

    def test_hidden_frame_does_not_sample_cursor_and_keeps_low_frequency(self):
        tick, pet, counter = fake_pet(Point(300, 400), visible=False)
        pet.bubble_win.isVisible.return_value = True
        tick(pet)
        counter.assert_not_called()
        pet.bubble_win.hide.assert_called_once()
        pet.frame.setInterval.assert_called_once_with(250)
        pet._face.assert_not_called()

    def test_drag_and_fall_use_single_sample_without_interaction(self):
        for state in ("dragging", "airborne"):
            with self.subTest(state=state):
                point = Point(320, 480)
                tick, pet, counter = fake_pet(
                    point, dragging=(state == "dragging"),
                    airborne=(state == "airborne"))
                tick(pet)
                counter.assert_called_once_with()
                pet._act.assert_not_called()
                pet._check_cursor_social.assert_not_called()
                pet._face.assert_called_once_with(10.0, point)
                if state == "dragging":
                    pet._swing.assert_called_once()
                else:
                    pet._fall.assert_called_once()

    def test_injected_cursor_never_reads_os_and_standalone_refreshes(self):
        sample = Point(315, 310)
        read = Mock(return_value=sample)
        env = {"cursor_pos": read, "SIT_DROP": 34.0}
        hover = method("Pet", "_hover_body", env)
        fig = method("Pet", "_cursor_fig", env)
        opacity = method("Pet", "_opacity_target", env)
        pet = types.SimpleNamespace(
            px=300, py=400, s=1.0,
            st={"transparency_mode": True},
            dragging=False, menu_open=False, bubble_hover=False,
            press_pos=None, _seat_kind="stand")

        self.assertTrue(hover(pet, sample))
        self.assertEqual(fig(pet, sample), (15.0, -90.0))
        self.assertEqual(opacity(pet, sample), 1.0)
        read.assert_not_called()
        self.assertTrue(hover(pet))
        self.assertEqual(fig(pet), (15.0, -90.0))
        self.assertEqual(opacity(pet), 1.0)
        self.assertEqual(read.call_count, 3)

    def test_ctrl_drag_does_not_resample_provided_cursor(self):
        point = Point(321, 480)
        read = Mock(return_value=point)
        fake_user32 = types.SimpleNamespace(GetAsyncKeyState=lambda vk: 0)
        drag = method("Pet", "_poll_ctrl_drag", {
            "cursor_pos": read, "IS_WIN": True,
            "ctypes": types.SimpleNamespace(
                windll=types.SimpleNamespace(user32=fake_user32))})
        pet = types.SimpleNamespace(
            _ctrl_drag_offset=None, _ctrl_drag_left_down=False)
        drag(pet, point)
        read.assert_not_called()
        drag(pet)
        read.assert_called_once_with()

    def test_dependent_methods_keep_optional_standalone_cursor(self):
        targets = {
            "Pet": ["_hover_body", "_poll_ctrl_drag", "_act", "_move",
                    "_check_chase", "_check_cursor_social", "_cursor_fig",
                    "_face", "_opacity_target", "_fade"],
            "BubbleWin": ["cursor_over_content"],
        }
        for cls in TREE.body:
            if not isinstance(cls, ast.ClassDef) or cls.name not in targets:
                continue
            for fn in cls.body:
                if not isinstance(fn, ast.FunctionDef) or fn.name not in targets[cls.name]:
                    continue
                with self.subTest(method=f"{cls.name}.{fn.name}"):
                    self.assertEqual(fn.args.args[-1].arg, "cur")
                    self.assertIsInstance(fn.args.defaults[-1], ast.Constant)
                    self.assertIsNone(fn.args.defaults[-1].value)


if __name__ == "__main__":
    unittest.main()
