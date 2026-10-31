import ast
import logging
import math
import random
import time
import unittest
from pathlib import Path
from types import SimpleNamespace


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
TREE = ast.parse(SOURCE)
PET = next(node for node in TREE.body if isinstance(node, ast.ClassDef) and node.name == "Pet")


def constant(name):
    return ast.literal_eval(next(
        node.value for node in TREE.body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == name for t in node.targets)
    ))


def load_methods():
    functions = [node for node in PET.body
                 if isinstance(node, ast.FunctionDef) and node.name in {"start", "_finish_hands"}]
    helper = next(node for node in TREE.body
                  if isinstance(node, ast.FunctionDef) and node.name == "_smooth")
    ctx = {
        "Pose": object,
        "time": time,
        "random": random,
        "math": math,
        "log": logging.getLogger("nicholas-gesture-test"),
        "ACT_DUR": constant("ACT_DUR"),
        "HAND_SHAPES": constant("HAND_SHAPES"),
        "HAND_STIFF": constant("HAND_STIFF"),
        "URGENT_ACTS": constant("URGENT_ACTS"),
        "HAND_RELAXED": constant("HAND_RELAXED"),
        "TALK_ACTS": set(),
        "MOVING": (),
        "natural_bend": lambda side, point, previous: 1,
    }
    strength = next(node for node in TREE.body
                    if isinstance(node, ast.FunctionDef) and node.name == "nicholas_wake_overlay_strength")
    stale = next(node for node in TREE.body
                 if isinstance(node, ast.FunctionDef) and node.name == "nicholas_wake_gesture_stale")
    overlay = next(node for node in TREE.body
                   if isinstance(node, ast.FunctionDef) and node.name == "nicholas_wake_overlay_strength")
    code = ast.Module(body=[helper, strength, overlay, stale, *functions], type_ignores=[])
    exec(compile(code, "Nicholas.py", "exec"), ctx)
    return ctx["start"], ctx["_finish_hands"]


class FakePet:
    def __init__(self):
        self.bubble = None
        self.talk = ("", 0.0, 0.0)
        self._act_seen = "idle"
        self._act_switch = 0.0
        self._hold_tgt = None
        self._last_tgt = None
        self._hcur = None
        self._hvel = [[0.0, 0.0], [0.0, 0.0]]
        self._ht = 0.0
        self._bend = [1, 1]
        self._bendv = [None, None]

    def _body_springs(self, pose, activity, elapsed):
        pass

    def _notice_live(self):
        return False


def pose(laptop="hand_l"):
    return SimpleNamespace(
        hands=((-23.5, -49.0), (23.5, -49.0)),
        hand_shape=("rest", "rest"),
        laptop=laptop, side=False, eyes="open", brows="neutral",
        look=(0.0, 0.0), elbows=None,
    )


class NicholasWakePersistentGestureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        start, finish = load_methods()
        cls.start = staticmethod(start)
        cls.finish = staticmethod(finish)

    def test_gesture_starts_on_wake_event_and_survives_busy_idle_frames(self):
        pet = FakePet()
        self.start(pet, "wake_ack", 2.4)
        self.assertEqual(pet.activity, "wake_ack")
        pet.activity = "idle"
        frame = pose()
        self.finish(pet, frame, "idle", pet._wake_ack_t0 + 0.6)
        self.assertLess(frame.hands[1][1], -75)
        self.assertEqual(frame.hand_shape, ("rest", "palm"))
        self.assertEqual(frame.look, (0.0, -0.15))

    def test_wake_gesture_survives_new_activity_after_local_command(self):
        pet = FakePet()
        self.start(pet, "wake_ack", 2.4)
        wake_at = pet._wake_ack_t0
        self.start(pet, "idle", 4.0)
        frame = pose()
        self.finish(pet, frame, "idle", wake_at + 0.55)
        self.assertEqual(frame.hand_shape, ("rest", "palm"))
        self.assertLess(frame.hands[1][1], -75)

    def test_gesture_wins_over_idle_hand_hold_and_laptop_animation(self):
        pet = FakePet()
        self.start(pet, "wake_ack", 2.4)
        pet._hold_tgt = [[-23.5, -49.0], [23.5, -49.0]]
        pet._act_seen = "wake_ack"
        frame = pose(laptop="flying")
        self.finish(pet, frame, "idle", pet._wake_ack_t0 + 0.5)
        self.assertLess(frame.hands[1][1], -75)
        self.assertEqual(frame.hand_shape[1], "palm")

    def test_hand_is_down_before_any_wake_name(self):
        for activity in ("idle", "work_sit", "sit_edge"):
            pet = FakePet()
            frame = pose()
            self.finish(pet, frame, activity, 12345.0)
            self.assertNotEqual(frame.hand_shape[1], "palm")
            self.assertGreater(frame.hands[1][1], -60)

    def test_after_duration_regular_idle_motion_is_restored(self):
        pet = FakePet()
        self.start(pet, "wake_ack", 2.4)
        frame = pose()
        pet._wake_ack_released_at = pet._wake_ack_t0 + 1.0
        self.finish(pet, frame, "idle", pet._wake_ack_t0 + 2.5)
        self.assertNotEqual(frame.hand_shape[1], "palm")
        self.assertGreater(frame.hands[1][1], -60)

    def test_build_pose_and_paint_keep_visual_components(self):
        build = next(x for x in PET.body if isinstance(x, ast.FunctionDef) and x.name == "build_pose")
        paint = next(x for x in PET.body if isinstance(x, ast.FunctionDef) and x.name == "paintEvent")
        self.assertIn("nicholas_listening_pose(", ast.unparse(build))
        self.assertIn("draw_nicholas(p, pose)", ast.unparse(paint))
        self.assertIn("paint_with_opacity(self, self.opacity, draw)", ast.unparse(paint))


if __name__ == "__main__":
    unittest.main()
