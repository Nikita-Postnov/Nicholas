"""Проверки адаптивного интервала кадров и измерителя CPU без запуска Qt."""
import ast
import os
from pathlib import Path
import time
import unittest

SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"
NAMES = {"nicholas_frame_interval", "NicholasCpuMeter"}


def load_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
    nodes = [
        node for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in NAMES
    ]
    if {node.name for node in nodes} != NAMES:
        raise AssertionError("Отсутствуют вспомогательные функции производительности")
    namespace = {"os": os, "time": time}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(SOURCE), "exec"),
         namespace)
    return namespace


class ResourceSaverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ns = load_helpers()
        cls.interval = staticmethod(ns["nicholas_frame_interval"])
        cls.meter_class = ns["NicholasCpuMeter"]

    def test_idle_and_sleep_use_fewer_updates(self):
        self.assertEqual(self.interval("idle"), 66)
        self.assertEqual(self.interval("work_sit"), 66)
        self.assertEqual(self.interval("sleep"), 100)
        self.assertEqual(self.interval("nap_desk"), 100)
        self.assertEqual(self.interval("idle", visible=False), 250)

    def test_movement_gestures_and_voice_bubble_remain_smooth(self):
        self.assertEqual(self.interval("walk"), 33)
        self.assertEqual(self.interval("idle", moving=True), 33)
        self.assertEqual(self.interval("idle", airborne=True), 33)
        self.assertEqual(self.interval("idle", dragging=True), 33)
        self.assertEqual(self.interval("idle", bubble=True), 33)
        self.assertEqual(self.interval("idle", transition=True), 33)
        self.assertEqual(self.interval("idle", hovering=True), 33)

    def test_setting_disabled_retains_original_frame_rate(self):
        for activity in ("idle", "work_stand", "sleep", "jump"):
            self.assertEqual(self.interval(activity, resource_saver=False), 33)

    def test_cpu_meter_normalizes_usage_by_logical_processor_count(self):
        meter = self.meter_class()
        meter._cores = 8
        meter._wall, meter._cpu = 10.0, 1.0
        self.assertIsNone(meter.sample(wall=10.2, cpu=1.1))
        self.assertEqual(meter.sample(wall=12.0, cpu=5.0), 25.0)
        self.assertEqual(meter.sample(wall=13.0, cpu=5.0), 0.0)
        self.assertEqual(meter.sample(wall=14.0, cpu=200.0), 100.0)


if __name__ == "__main__":
    unittest.main()
