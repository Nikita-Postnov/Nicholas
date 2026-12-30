"""Проверки плавности перемещения Николаса без запуска Qt и Windows."""
import ast
from pathlib import Path
from types import SimpleNamespace
import unittest


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))


def isolated_function(name, class_name=None):
    nodes = TREE.body
    if class_name is not None:
        cls = next(n for n in nodes if isinstance(n, ast.ClassDef) and n.name == class_name)
        nodes = cls.body
    fn = next(n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == name)
    namespace = {"QPoint": object}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "Nicholas.py", "exec"), namespace)
    return namespace[name]


class SmoothWalkingTests(unittest.TestCase):
    def test_active_movement_is_about_60_fps(self):
        interval = isolated_function("nicholas_frame_interval")
        for kwargs in (
            {"moving": True},
            {"airborne": True},
            {"dragging": True},
            {"transition": True},
            {"resource_saver": False},
            {"moving": True, "resource_saver": True, "bubble": True},
        ):
            with self.subTest(kwargs=kwargs):
                self.assertEqual(interval("walk", **kwargs), 16)

    def test_idle_and_hidden_windows_keep_resource_savings(self):
        interval = isolated_function("nicholas_frame_interval")
        self.assertEqual(interval("idle"), 66)
        self.assertEqual(interval("sleep"), 100)
        self.assertEqual(interval("idle", bubble=True), 33)
        self.assertEqual(interval("idle", hovering=True), 33)
        self.assertEqual(interval("walk"), 33)
        self.assertEqual(interval("walk", moving=True, visible=False), 250)

    def test_walking_distance_depends_on_elapsed_time_not_fps(self):
        move = isolated_function("_move", class_name="Pet")

        def walk_for_one_second(fps):
            pet = SimpleNamespace(
                activity="walk",
                _seat_k=0.0,
                _needs_pickup=lambda: False,
                airborne=False,
                act={"go_at": 0.0},
                moving=False,
                _bounds=lambda edges=False: (0.0, 1000.0),
                energy=80.0,
                s=1.0,
                walk_target=200.0,
                px=0.0,
                facing=1,
                walk_phase=0.0,
            )
            for frame in range(fps):
                move(pet, 1.0 / fps, 10.0 + frame / fps)
            return pet.px, pet.walk_phase

        x30, phase30 = walk_for_one_second(30)
        x60, phase60 = walk_for_one_second(60)
        self.assertAlmostEqual(x30, 52.0, places=5)
        self.assertAlmostEqual(x60, x30, places=5)
        self.assertAlmostEqual(phase60, phase30, places=5)


if __name__ == "__main__":
    unittest.main()
