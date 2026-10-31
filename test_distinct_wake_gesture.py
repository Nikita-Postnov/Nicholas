import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
PET = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "Pet")


def pet_method(name):
    return next(n for n in PET.body if isinstance(n, ast.FunctionDef) and n.name == name)


def top_function(name):
    return next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == name)


class ListeningGestureDistinctnessTests(unittest.TestCase):
    def test_newspaper_is_held_at_chest_not_in_wake_hand_position(self):
        pose = ast.unparse(pet_method("build_pose"))
        paper = ast.unparse(top_function("_draw_newspaper"))
        unfold = ast.unparse(top_function("draw_nicholas"))
        self.assertIn("pose.hands = ((-27.0, -78 + 15 * pose.peek), (27.0, -78 + 15 * pose.peek))", pose)
        self.assertIn("QRectF(-28, -98 + off, 56, 40)", paper)
        self.assertIn("p.translate(0, -78)", unfold)
        self.assertIn("p.translate(0, 78)", unfold)
        self.assertNotIn("p.translate(0, -101)", unfold)

    def test_spontaneous_speech_gestures_stay_lower_than_wake_palm(self):
        finish = ast.unparse(pet_method("_finish_hands"))
        self.assertIn("tgt[1] = [31.0, -83.0 + 1.4 * math.sin(now * 9.0)]", finish)
        self.assertIn("tgt[1] = [30.0 + 2.0 * math.sin(now * 8.0), -79.0]", finish)
        self.assertIn("tgt[1] = [23.5 + 12.5 * strength, -49.0 - 73.0 * strength]", finish)
        self.assertIn("wake_active = strength > 0.0", finish)
        self.assertIn('pose.hand_shape = (pose.hand_shape[0], "palm" if strength > 0.25 else "open")', SOURCE.read_text(encoding="utf-8"))

    def test_wake_event_is_separate_from_background_news_and_greetings(self):
        start = ast.unparse(pet_method("start"))
        greet = ast.unparse(pet_method("greet"))
        self.assertIn("if name == 'wake_ack':", start)
        self.assertNotIn("start('wake_ack'", greet)
        self.assertIn("self.start('happy')", greet)
        app = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
        actual_activations = []
        for method in app.body:
            if not isinstance(method, ast.FunctionDef):
                continue
            if "start('wake_ack'" in ast.unparse(method):
                actual_activations.append(method.name)
        self.assertCountEqual(
            actual_activations,
            ["_on_wake_acknowledged", "_on_wake_detected"],
        )


if __name__ == "__main__":
    unittest.main()
