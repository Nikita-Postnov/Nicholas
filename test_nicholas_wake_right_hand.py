import ast
import math
import unittest
from pathlib import Path
from types import SimpleNamespace


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def load_gesture():
    functions = [node for node in TREE.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("nicholas_listening_pose", "nicholas_listening_strength",
                                   "nicholas_wake_overlay_strength")]
    namespace = {
        "Pose": object,
        "_smooth": lambda x: x * x * (3.0 - 2.0 * x),
    }
    code = compile(ast.Module(body=functions, type_ignores=[]), "Nicholas.py", "exec")
    exec(code, namespace)
    return namespace["nicholas_listening_pose"]


def load_overlay_strength():
    functions = [node for node in TREE.body if isinstance(node, ast.FunctionDef)
                 and node.name in ("nicholas_listening_strength", "nicholas_wake_overlay_strength")]
    namespace = {"_smooth": lambda x: x * x * (3.0 - 2.0 * x)}
    exec(compile(ast.Module(body=functions, type_ignores=[]), "Nicholas.py", "exec"), namespace)
    return namespace["nicholas_wake_overlay_strength"]


class NicholasWakeHandTests(unittest.TestCase):
    def test_raises_only_right_hand_and_keeps_laptop_in_left(self):
        gesture = load_gesture()
        pose = SimpleNamespace()
        gesture(pose, 0.7, 2.4)
        self.assertEqual(pose.hands[0], (-23.5, -49.0))
        self.assertLess(pose.hands[1][1], -110)
        self.assertGreater(pose.hands[1][0], 33)
        self.assertEqual(pose.hand_shape, ("rest", "palm"))
        self.assertEqual(pose.laptop, "hand_l")
        self.assertEqual(pose.eyes, "open")
        self.assertEqual(pose.brows, "raised")

    def test_hand_moves_naturally_and_returns_to_rest(self):
        gesture = load_gesture()
        positions = []
        for elapsed in (0.0, 0.16, 0.32, 1.5, 2.1, 2.4):
            pose = SimpleNamespace()
            gesture(pose, elapsed, 2.4)
            positions.append(pose.hands[1][1])
            self.assertEqual(pose.laptop, "hand_l")
        self.assertEqual(positions[0], -49.0)
        self.assertLess(positions[1], positions[0])
        self.assertLess(positions[2], positions[1])
        self.assertEqual(positions[2], positions[3])
        self.assertEqual(positions[3], positions[-1])
        released = []
        for delay in (0.0, 0.2, 0.42, 0.7):
            pose = SimpleNamespace()
            gesture(pose, 2.4 + delay, 2.4, delay)
            released.append(pose.hands[1][1])
        self.assertGreater(released[1], released[0])
        self.assertEqual(released[-1], -49.0)

    def test_hand_stays_down_before_first_wake_name(self):
        strength = load_overlay_strength()
        for now in (0.0, 5.0, 3600.0, 1e6):
            self.assertEqual(strength(None, None, now), 0.0)

    def test_hand_raises_while_listening_and_lowers_after_release(self):
        strength = load_overlay_strength()
        self.assertEqual(strength(100.0, None, 100.0), 0.0)
        self.assertEqual(strength(100.0, None, 101.0), 1.0)
        self.assertGreater(strength(100.0, 101.0, 101.2), 0.0)
        self.assertEqual(strength(100.0, 101.0, 101.5), 0.0)
        self.assertEqual(strength(100.0, 101.0, 5000.0), 0.0)

    def test_render_path_does_not_use_sentinel_start_time(self):
        self.assertNotIn('getattr(self, "_wake_ack_t0", -1e9)', SOURCE)
        self.assertIn('nicholas_wake_overlay_strength(wake_started, wake_released, now)', SOURCE)

    def test_wake_is_wired_to_gesture_in_render_path(self):
        self.assertIn('elif a == "wake_ack":', SOURCE)
        self.assertIn('nicholas_listening_pose(', SOURCE)
        self.assertIn('pet.start("wake_ack", 2.4)', SOURCE)
        self.assertIn('"wake_ack": 25.0', SOURCE)
        self.assertIn('"wake_ack": (2.4, 2.4)', SOURCE)
        self.assertIn('"wake", "jump", "wake_ack"', SOURCE)

    def test_local_command_paths_remain_independent_of_gesture(self):
        trigger = SOURCE.split("def _on_wake_detected(", 1)[1].split("\n    def ", 1)[0]
        self.assertLess(trigger.index('pet.start("wake_ack", 2.4)'),
                        trigger.index('parse_windows_pc_command('))
        self.assertIn('execute_windows_pc_command(action)', trigger)
        self.assertIn('self._npcore_chat._resume_voice()', trigger)


if __name__ == "__main__":
    unittest.main()
