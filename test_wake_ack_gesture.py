import ast
import unittest
from pathlib import Path

tree = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8"))
pet = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "Pet")
app = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
whole_pet = ast.unparse(pet)
wake = ast.unparse(next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == "_on_wake_detected"))


class WakeGestureTests(unittest.TestCase):
    def test_detected_name_starts_gesture_before_command(self):
        self.assertIn('self.pet.start(\'wake_ack\', 1.5)', wake)
        self.assertLess(wake.index("wake_ack"), wake.index("remaining_nicholas_command"))

    def test_gesture_keeps_open_laptop_and_lifts_right_hand(self):
        self.assertIn("a == 'wake_ack'", whole_pet)
        self.assertIn("pose.laptop = 'open'", whole_pet)
        self.assertIn("pose.grip = (True, False)", whole_pet)
        self.assertIn("pose.hand_shape = ('rest', 'open')", whole_pet)


if __name__ == "__main__":
    unittest.main()
