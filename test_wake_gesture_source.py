import ast
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8"))
APP = next(item for item in TREE.body if isinstance(item, ast.ClassDef) and item.name == "NicholasApp")
PET = next(item for item in TREE.body if isinstance(item, ast.ClassDef) and item.name == "Pet")


def method(owner, name):
    return next(item for item in owner.body
                if isinstance(item, ast.FunctionDef) and item.name == name)


class WakeGestureSourceTests(unittest.TestCase):
    def test_wake_hand_is_started_only_in_confirmed_voice_handlers(self):
        uses = []
        for owner in (APP, PET):
            for item in owner.body:
                if not isinstance(item, ast.FunctionDef):
                    continue
                for call in ast.walk(item):
                    if (isinstance(call, ast.Call) and call.args
                            and isinstance(call.args[0], ast.Constant)
                            and call.args[0].value == "wake_ack"):
                        uses.append((owner.name, item.name))
        self.assertEqual(sorted(uses), [
            ("NicholasApp", "_on_wake_acknowledged"),
            ("NicholasApp", "_on_wake_detected"),
        ])

    def test_automatic_greeting_does_not_raise_wake_hand(self):
        greet = ast.unparse(method(PET, "greet"))
        animate = ast.unparse(method(PET, "_act"))
        message = ast.unparse(method(APP, "_on_msg"))
        self.assertIn("self.start('happy')", greet)
        self.assertNotIn("self.start('wave')", greet)
        self.assertIn("elif a == 'wake':", animate)
        self.assertIn("self.start('happy')", animate)
        self.assertNotIn("self.start('wave')", animate)
        self.assertIn("self.pet.start('idle', 1.2)", message)
        self.assertNotIn("self.pet.start('wave')", message)

    def test_diagnostics_identify_whether_the_voice_gesture_was_triggered(self):
        lines = ast.unparse(next(item for item in TREE.body
                                 if isinstance(item, ast.FunctionDef)
                                 and item.name == "nicholas_diagnostic_lines"))
        self.assertIn("Последнее подтверждение имени для жеста", lines)
        self.assertIn("last_wake_ack_at", lines)
        self.assertIn("Текущая анимация персонажа", lines)
        acknowledged = ast.unparse(method(APP, "_on_wake_acknowledged"))
        detected = ast.unparse(method(APP, "_on_wake_detected"))
        self.assertIn("last_wake_ack_at", acknowledged)
        self.assertIn("last_wake_ack_at", detected)


if __name__ == "__main__":
    unittest.main()
