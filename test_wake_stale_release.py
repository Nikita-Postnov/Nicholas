import ast
import unittest
from pathlib import Path
from types import SimpleNamespace

import test_nicholas_wake_persistent_gesture as gesture_test


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
PET = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "Pet")
WAKE = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasWakeListener")
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")


def method(owner, name):
    return next(n for n in owner.body if isinstance(n, ast.FunctionDef) and n.name == name)


def guard():
    fn = next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
              and n.name == "nicholas_wake_gesture_stale")
    env = {}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                 str(SOURCE), "exec"), env)
    return env[fn.name]


class WakeGestureStaleReleaseTests(unittest.TestCase):
    def test_no_command_progress_releases_ghost_gesture(self):
        expired = guard()
        self.assertFalse(expired(100.0, 100.0, 102.9))
        self.assertTrue(expired(100.0, 100.0, 103.0))
        self.assertTrue(expired(100.0, 100.0, 110.0))

    def test_active_command_continues_to_hold_arm(self):
        expired = guard()
        self.assertFalse(expired(100.0, 103.3, 104.0))
        self.assertFalse(expired(100.0, 108.0, 110.0))
        self.assertTrue(expired(100.0, 109.9, 112.0))
        self.assertFalse(expired(100.0, 100.0, 99.9))

    def test_renderer_releases_stale_arm_and_returns_to_regular_pose(self):
        start, finish = gesture_test.load_methods()
        pet = gesture_test.FakePet()
        start(pet, "wake_ack", 2.4)
        began = pet._wake_ack_t0
        wake = SimpleNamespace(last_wake_progress_at=began, paused=False)
        pet.parent_app = SimpleNamespace(wake=wake)
        released = []
        def release():
            pet._wake_ack_released_at = began + 2.8
            released.append(True)
        pet.release_wake_ack = release
        pet.activity = "idle"
        frame = gesture_test.pose()
        finish(pet, frame, "idle", began + 3.3)
        self.assertTrue(released)
        self.assertNotEqual(frame.hand_shape[1], "palm")
        self.assertGreater(frame.hands[1][1], -75)

    def test_renderer_does_not_interrupt_continuous_recognized_phrase(self):
        start, finish = gesture_test.load_methods()
        pet = gesture_test.FakePet()
        start(pet, "wake_ack", 2.4)
        began = pet._wake_ack_t0
        wake = SimpleNamespace(last_wake_progress_at=began + 3.5, paused=False)
        pet.parent_app = SimpleNamespace(wake=wake)
        pet.release_wake_ack = lambda: self.fail("Gesture ended while command progressed")
        pet.activity = "idle"
        frame = gesture_test.pose()
        finish(pet, frame, "idle", began + 4.0)
        self.assertEqual(frame.hand_shape[1], "palm")
        self.assertLess(frame.hands[1][1], -100)

    def test_paused_wake_listener_releases_gesture_even_before_timeout(self):
        start, finish = gesture_test.load_methods()
        pet = gesture_test.FakePet()
        start(pet, "wake_ack", 2.4)
        began = pet._wake_ack_t0
        wake = SimpleNamespace(last_wake_progress_at=began, paused=True)
        pet.parent_app = SimpleNamespace(wake=wake)
        pet.release_wake_ack = lambda: setattr(pet, "_wake_ack_released_at", began)
        frame = gesture_test.pose()
        finish(pet, frame, "idle", began + 0.9)
        self.assertIsNotNone(pet._wake_ack_released_at)
        self.assertNotEqual(frame.hand_shape[1], "palm")

    def test_recognizer_updates_progress_without_retriggering_wake(self):
        listener = ast.unparse(method(WAKE, "_listen"))
        self.assertIn("self._last_wake_command_progress = ''", listener)
        self.assertIn("progress_command = remaining_nicholas_command(phrase_now)", listener)
        self.assertIn("self.last_wake_progress_at = time.monotonic()", listener)
        ack = ast.unparse(method(APP, "_on_wake_acknowledged"))
        self.assertIn("self.wake.last_wake_progress_at = time.monotonic()", ack)
        hand = ast.unparse(method(PET, "_finish_hands"))
        self.assertIn("nicholas_wake_gesture_stale(", hand)
        self.assertIn("self.release_wake_ack()", hand)


if __name__ == "__main__":
    unittest.main()
