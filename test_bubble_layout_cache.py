"""Pure-Python regression tests for BubbleWin's cached Qt text measurements."""
import ast
import types
import unittest
from pathlib import Path
from unittest.mock import Mock

SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


class Rect:
    def __init__(self, x=0, y=0, w=0, h=0):
        self._x, self._y, self._w, self._h = x, y, w, h

    def x(self):
        return self._x

    def y(self):
        return self._y

    def width(self):
        return self._w

    def height(self):
        return self._h

    def left(self):
        return self._x

    def right(self):
        return self._x + self._w

    def top(self):
        return self._y

    def bottom(self):
        return self._y + self._h

    def size(self):
        return self._w, self._h

    def toAlignedRect(self):
        return self


class Screen:
    def __init__(self):
        self.width = 1920
        self.dpi = 96
        self.scale = 1

    def availableGeometry(self):
        return Rect(0, 0, self.width, 1080)

    def logicalDotsPerInch(self):
        return self.dpi

    def devicePixelRatio(self):
        return self.scale


class Font:
    def setItalic(self, value):
        self.italic = value

    def setPixelSize(self, value):
        self.pixels = value


class Metrics:
    calls = 0

    def __init__(self, font):
        type(self).calls += 1
        self.font = font

    def boundingRect(self, rect, flags, text):
        # Include explicit line breaks and emulate width-limited wrapping.
        chars = max((len(line) for line in text.split("\n")), default=0)
        width = min(rect.width(), chars * 6)
        lines = max(1, len(text.split("\n")))
        return Rect(0, 0, width, 18 * lines)

    def height(self):
        return 18

    def lineSpacing(self):
        return 18

    def horizontalAdvance(self, text):
        return len(text) * 6


def extracted_sync(screen):
    cls = next(n for n in TREE.body
               if isinstance(n, ast.ClassDef) and n.name == "BubbleWin")
    node = next(n for n in cls.body
                if isinstance(n, ast.FunctionDef) and n.name == "sync")
    env = {
        "QRectF": Rect,
        "QPointF": lambda x, y: (x, y),
        "QPoint": lambda x, y: (x, y),
        "QFontMetricsF": Metrics,
        "QGuiApplication": types.SimpleNamespace(
            screenAt=lambda p: screen, primaryScreen=lambda: screen),
        "Qt": types.SimpleNamespace(CursorShape=types.SimpleNamespace(
            PointingHandCursor=1, ArrowCursor=0)),
        "bubble_content_width": lambda tw, fw, scale, width: max(tw, fw),
        "IS_WIN": False,
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]),
                 "Nicholas.py", "exec"), env)
    return env["sync"]


def bubble():
    obj = types.SimpleNamespace(
        TAIL=11.0, _layout_cache_key=None, _layout_cache_size=None,
        font_=Font(), foot_font=Font(), flags_=0,
        pet=types.SimpleNamespace(st={"always_on_top": True}),
        setCursor=Mock(), update=Mock(), hide=Mock(), show=Mock(),
        _keep_behind_foreground=Mock(), isVisible=lambda: True,
        _last_layer_check_at=0.0,
    )
    obj._geometry = Rect(0, 0, 0, 0)
    obj.geometry = lambda: obj._geometry
    obj.setGeometry = lambda rect: setattr(obj, "_geometry", rect)
    return obj


class BubbleLayoutCacheTests(unittest.TestCase):
    def setUp(self):
        Metrics.calls = 0
        self.screen = Screen()
        self.sync = extracted_sync(self.screen)
        self.win = bubble()

    def render(self, *, text="Напоминание: ТЕСТ", footer="ЛКМ — Готово",
               quiet=False, scale=1.0, head_x=420):
        self.sync(self.win, text, 1.0, head_x, 500, 460, scale,
                  footer=footer, quiet=quiet)

    def test_repeated_frames_and_movement_measure_only_once(self):
        self.render()
        self.assertEqual(Metrics.calls, 2)  # message + action footer
        for i in range(180):
            self.render(head_x=420 + i)
        self.assertEqual(Metrics.calls, 2)
        self.assertEqual(self.win.update.call_count, 181)
        self.assertEqual(self.win.setCursor.call_count, 1)
        self.assertEqual(self.win.footer, "ЛКМ — Готово")
        self.assertGreater(self.win.text_h, 0)

    def test_remeasure_on_text_footer_font_scale_screen_changes(self):
        self.render()
        self.render(text="Напоминание: ДРУГОЙ ТЕКСТ")
        self.assertEqual(Metrics.calls, 4)
        self.render(text="Напоминание: ДРУГОЙ ТЕКСТ", footer="")
        self.assertEqual(Metrics.calls, 5)
        self.render(text="Напоминание: ДРУГОЙ ТЕКСТ", footer="", quiet=True)
        self.assertEqual(Metrics.calls, 6)
        self.render(text="Напоминание: ДРУГОЙ ТЕКСТ", footer="", quiet=True, scale=1.4)
        self.assertEqual(Metrics.calls, 7)
        self.screen.dpi = 120
        self.render(text="Напоминание: ДРУГОЙ ТЕКСТ", footer="", quiet=True, scale=1.4)
        self.assertEqual(Metrics.calls, 8)
        self.screen.width = 1600
        self.render(text="Напоминание: ДРУГОЙ ТЕКСТ", footer="", quiet=True, scale=1.4)
        self.assertEqual(Metrics.calls, 9)

    def test_multiline_text_and_footer_height_are_stable(self):
        self.render(text="Строка 1\nСтрока 2", footer="ЛКМ — Готово\nПКМ — скрыть")
        text_height = self.win.text_h
        size = self.win._layout_cache_size
        self.render(text="Строка 1\nСтрока 2", footer="ЛКМ — Готово\nПКМ — скрыть")
        self.assertEqual(self.win.text_h, text_height)
        self.assertEqual(self.win._layout_cache_size, size)
        self.assertEqual(Metrics.calls, 2)


if __name__ == "__main__":
    unittest.main()
