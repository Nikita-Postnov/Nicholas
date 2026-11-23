"""Regression tests for inexpensive idle drawing and cached matrix rain geometry."""
import ast
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase, main
from unittest.mock import Mock


TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))


def function(name, env=None):
    fn = next(n for n in TREE.body
              if isinstance(n, ast.FunctionDef) and n.name == name)
    ns = {"lru_cache": lru_cache, "QPainter": object, "Pose": object, **(env or {})}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "Nicholas.py", "exec"), ns)
    return ns[name]


def original_drop_layout(cols, rows):
    """Reference formula from the previous uncached renderer."""
    drops = []
    for c in range(cols):
        seed = (c * 2654435761) & 0xFFFF
        for d in (0, 1):
            sd = (seed * (d + 3)) & 0xFFFF
            speed = 6.0 + (sd % 10)
            length = 6 + (sd >> 4) % 8
            period = rows + length + (sd >> 8) % 5
            drops.append((c, sd, speed, length, period, (sd % 97) + d * period / 2))
    return tuple(drops)


class VectorStaticWorkTests(TestCase):
    def setUp(self):
        self.layout = function("_matrix_drop_layout")

    def test_same_geometry_reuses_cached_immutable_tuple(self):
        first = self.layout(14, 10)
        self.assertIs(first, self.layout(14, 10))
        self.assertEqual(self.layout.cache_info().misses, 1)
        self.assertEqual(self.layout.cache_info().hits, 1)
        self.assertIsInstance(first, tuple)
        self.assertEqual(len(first), 28)
        self.assertTrue(all(isinstance(drop, tuple) for drop in first))

    def test_parameters_match_previous_renderer(self):
        for cols, rows in [(1, 1), (14, 10), (22, 30), (80, 1), (1, 72)]:
            with self.subTest(cols=cols, rows=rows):
                self.assertEqual(self.layout(cols, rows), original_drop_layout(cols, rows))

    def test_geometry_change_invalidates_cache_and_cache_is_bounded(self):
        base = self.layout(14, 10)
        changed = self.layout(14, 11)
        self.assertIsNot(base, changed)
        self.assertEqual(self.layout.cache_info().misses, 2)
        for cols in range(1, 45):
            self.layout(cols, 9)
        self.assertLessEqual(self.layout.cache_info().currsize, 32)

    def test_animated_glyphs_still_use_live_time(self):
        fn = next(n for n in TREE.body
                  if isinstance(n, ast.FunctionDef) and n.name == "_draw_matrix")
        src = ast.unparse(fn)
        self.assertIn("_matrix_drop_layout(cols, rows)", src)
        self.assertIn("(t * speed + off) % period", src)
        self.assertIn("flick = int(t * (3 + k))", src)
        self.assertIn("flick * 7", src)

    def test_empty_effects_skip_font_and_paint_work(self):
        count = Mock(side_effect=AssertionError("QFont must not be constructed"))
        effect = function("_draw_fx", {"QFont": count})
        painter = Mock()
        effect(painter, SimpleNamespace(fx=(), puff=-1.0, t=123.0))
        count.assert_not_called()
        painter.assert_not_called()

    def test_landing_dust_draws_even_without_text_effects(self):
        qfont = Mock(side_effect=AssertionError("dust must not allocate QFont"))
        effect = function("_draw_fx", {
            "QFont": qfont,
            "QPointF": lambda x, y: (x, y),
            "Qt": SimpleNamespace(PenStyle=SimpleNamespace(NoPen="no-pen")),
            "_c": Mock(return_value=object()),
        })
        painter = Mock()
        effect(painter, SimpleNamespace(fx=(), puff=0.35, t=1.0))
        qfont.assert_not_called()
        self.assertEqual(painter.drawEllipse.call_count, 6)
        self.assertEqual(painter.setPen.call_count, 6)

    def test_nontext_effect_does_not_allocate_font(self):
        qfont = Mock(side_effect=AssertionError("speed lines must not allocate QFont"))
        effect = function("_draw_fx", {
            "QFont": qfont,
            "QPointF": lambda x, y: (x, y),
            "_c": Mock(return_value=object()),
            "_pen": Mock(return_value=object()),
        })
        painter = Mock()
        effect(painter, SimpleNamespace(fx=("speed",), puff=-1.0, t=1.0))
        qfont.assert_not_called()
        self.assertEqual(painter.drawLine.call_count, 4)

    def test_nonempty_effect_still_constructs_font_and_renders(self):
        font = Mock()
        qfont = Mock(return_value=font)
        color = Mock(return_value=object())
        effect = function("_draw_fx", {"QFont": qfont, "_c": color,
                                       "QPointF": lambda x, y: (x, y),
                                       "math": __import__("math")})
        painter = Mock()
        effect(painter, SimpleNamespace(fx=("zzz",), puff=-1.0, t=0.0))
        qfont.assert_called_once_with("Segoe UI")
        self.assertEqual(painter.drawText.call_count, 3)
        self.assertEqual(font.setPixelSize.call_count, 3)


if __name__ == "__main__":
    main()
