import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def extract_functions(*names):
    nodes = [
        node for node in TREE.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    if len(nodes) != len(names):
        raise AssertionError("Missing animation functions")
    namespace = {}
    for name in ("LAPTOP_DOWN_ACTS", "LAPTOP_HUG_ACTS",
                 "LAPTOP_TUCK_ACTS", "LAPTOP_RIGHT_ACTS"):
        assignment = next(
            node for node in TREE.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == name
                    for target in node.targets)
        )
        namespace[name] = ast.literal_eval(assignment.value)
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "Nicholas.py", "exec"), namespace)
    return namespace


class NicholasWakeRightHandTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        functions = extract_functions("_smooth", "wake_ack_hand")
        cls.hand = staticmethod(functions["wake_ack_hand"])

    def test_gesture_reaches_head_height_smoothly(self):
        start = self.hand(0.0)
        halfway = self.hand(0.13)
        raised = self.hand(0.26)
        self.assertEqual(start, (23.5, -49.0))
        self.assertLess(raised[1], halfway[1])
        self.assertLess(halfway[1], start[1])
        self.assertAlmostEqual(raised[0], 31.0)
        self.assertAlmostEqual(raised[1], -111.0)

    def test_right_hand_stays_raised_while_listening(self):
        for second in (0.4, 0.7, 1.0, 1.3):
            x, y = self.hand(second)
            self.assertAlmostEqual(x, 31.0)
            self.assertAlmostEqual(y, -111.0)

    def test_gesture_returns_to_rest_at_end(self):
        x, y = self.hand(1.8)
        self.assertAlmostEqual(x, 23.5)
        self.assertAlmostEqual(y, -49.0)
        self.assertEqual(self.hand(5.0), (23.5, -49.0))

    def test_laptop_remains_in_left_hand(self):
        namespace = extract_functions("laptop_spot")
        func = namespace["laptop_spot"]
        class Pose:
            laptop = "none"
            sit = False
            sit_edge = False
            side = False
        self.assertEqual(func("wake_ack", Pose()), "hand_l")

    def test_voice_trigger_and_pose_target_are_connected(self):
        cls = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                   and any(isinstance(part, ast.FunctionDef)
                           and part.name == "_on_wake_detected" for part in node.body))
        wake = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                    and node.name == "_on_wake_detected")
        start_calls = [
            node for node in ast.walk(wake)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute) and node.func.attr == "start"
            and node.args and isinstance(node.args[0], ast.Constant)
            and node.args[0].value == "wake_ack"
        ]
        self.assertEqual(len(start_calls), 1)

        pet_class = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                         and any(isinstance(part, ast.FunctionDef) and part.name == "_finish_hands"
                                 for part in node.body))
        hands = next(node for node in pet_class.body
                     if isinstance(node, ast.FunctionDef) and node.name == "_finish_hands")
        listens = [
            node for node in ast.walk(hands)
            if isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
            and isinstance(node.test.left, ast.Name) and node.test.left.id == "a"
            and len(node.test.comparators) == 1
            and isinstance(node.test.comparators[0], ast.Constant)
            and node.test.comparators[0].value == "wake_ack"
        ]
        self.assertEqual(len(listens), 1)
        targets = [
            node for node in ast.walk(listens[0])
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
            and node.func.id == "wake_ack_hand"
        ]
        self.assertEqual(len(targets), 1)

    def test_hand_shape_and_spring_are_registered(self):
        constants = {
            name: next(node.value for node in TREE.body
                       if isinstance(node, ast.Assign)
                       and any(isinstance(target, ast.Name) and target.id == name
                               for target in node.targets))
            for name in ("HAND_SHAPES", "HAND_STIFF", "ACT_DUR", "URGENT_ACTS")
        }
        self.assertIn("wake_ack", ast.literal_eval(constants["ACT_DUR"]))
        self.assertIn("wake_ack", ast.literal_eval(constants["HAND_SHAPES"]))
        self.assertIn("wake_ack", ast.literal_eval(constants["HAND_STIFF"]))
        self.assertIn("wake_ack", ast.literal_eval(constants["URGENT_ACTS"]))


if __name__ == "__main__":
    unittest.main()
