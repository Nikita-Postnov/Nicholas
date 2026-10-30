import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


def source_tree():
    return ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))


def isolate_object(name, env):
    syntax = source_tree()
    node = next(
        value for value in syntax.body
        if isinstance(value, (ast.ClassDef, ast.FunctionDef)) and value.name == name
    )
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    exec(compile(module, str(SOURCE), "exec"), env)
    return env[name]


def isolate_pet_method(name):
    syntax = source_tree()
    pet = next(
        node for node in syntax.body
        if isinstance(node, ast.ClassDef) and node.name == "Pet"
    )
    node = next(
        value for value in pet.body
        if isinstance(value, ast.FunctionDef) and value.name == name
    )
    module = ast.Module(body=[node], type_ignores=[])
    ast.fix_missing_locations(module)
    env = {}
    exec(compile(module, str(SOURCE), "exec"), env)
    return env[name]


class FrameTimingsTests(unittest.TestCase):
    def setUp(self):
        self.clock = SimpleNamespace(now=0.0)
        self.logger = Mock()
        self.counter = isolate_object("FrameTimings", {
            "time": SimpleNamespace(perf_counter=lambda: self.clock.now),
            "log": self.logger,
        })

    def test_three_reports_then_stops(self):
        meter = self.counter(interval_s=10.0, windows=3)
        for index in range(4):
            self.clock.now = 10.0 * index
            meter.record("tick", self.clock.now - 0.005)
            meter.record("paint", self.clock.now - 0.007)
        self.assertEqual(self.logger.info.call_count, 3)
        self.assertEqual(meter.remaining, 0)
        self.clock.now = 1000
        meter.record("tick", 999)
        self.assertEqual(self.logger.info.call_count, 3)

    def test_average_and_max_are_reported(self):
        meter = self.counter(interval_s=5.0, windows=1)
        self.clock.now = 0.0
        meter.record("tick", -0.002)
        self.clock.now = 6.0
        meter.record("paint", 5.99)
        self.logger.info.assert_called_once()
        args = self.logger.info.call_args.args
        self.assertIn("tick:", args[2])
        self.assertIn("paint:", args[2])
        self.assertIn("максимум", args[2])


class PetMotionTests(unittest.TestCase):
    def test_same_coordinates_do_not_issue_move(self):
        move = Mock()
        fake = SimpleNamespace(
            px=140.0, py=180.0, s=1.0, FEET=48,
            width=lambda: 280, height=lambda: 380,
            x=lambda: 0, y=lambda: -152, move=move,
        )
        method = isolate_pet_method("_place")
        method(fake)
        move.assert_not_called()
        fake.px = 150.0
        method(fake)
        move.assert_called_once_with(10, -152)

    def test_bubble_cursor_sample_is_not_repeated(self):
        syntax = source_tree()
        pet = next(
            node for node in syntax.body
            if isinstance(node, ast.ClassDef) and node.name == "Pet"
        )
        bubble_method = next(
            node for node in pet.body
            if isinstance(node, ast.FunctionDef) and node.name == "_sync_bubble"
        )
        repeated = [
            node for node in ast.walk(bubble_method)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "cursor_over_content"
        ]
        self.assertEqual(repeated, [])


if __name__ == "__main__":
    unittest.main()
