import ast
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


def source_tree():
    return ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))


def isolate_function(name, env):
    node = next(
        node for node in source_tree().body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    exec(compile(module, str(SOURCE), "exec"), env)
    return env[name]


def isolate_method(class_name, method_name, env):
    owner = next(
        node for node in source_tree().body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    )
    node = next(
        node for node in owner.body
        if isinstance(node, ast.FunctionDef) and node.name == method_name
    )
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    exec(compile(module, str(SOURCE), "exec"), env)
    return env[method_name]


class WakeHoldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.strength = staticmethod(isolate_function(
            "nicholas_listening_strength", {
                "_smooth": lambda x: x * x * (3 - 2 * x),
            }
        ))

    def test_hand_rises_after_name(self):
        self.assertEqual(self.strength(0.0), 0.0)
        self.assertGreater(self.strength(0.16), 0.0)
        self.assertEqual(self.strength(0.32), 1.0)

    def test_hand_stays_up_for_short_and_long_phrases(self):
        for duration in (1.0, 2.4, 4.5, 8.0, 15.0):
            with self.subTest(duration=duration):
                self.assertAlmostEqual(self.strength(duration), 1.0)

    def test_release_is_gradual_only_after_recording_finished(self):
        self.assertEqual(self.strength(8.0, 0.0), 1.0)
        self.assertGreater(self.strength(8.0, 0.21), 0.0)
        self.assertLess(self.strength(8.0, 0.21), 1.0)
        self.assertAlmostEqual(self.strength(8.0, 0.42), 0.0)

    def test_no_stale_gesture_prior_to_activation(self):
        self.assertEqual(self.strength(-1.0), 0.0)

    def test_release_updates_activity_once(self):
        clock = SimpleNamespace(value=125.0)
        release = isolate_method("Pet", "release_wake_ack", {
            "time": SimpleNamespace(monotonic=lambda: clock.value),
        })
        pet = SimpleNamespace(
            _wake_ack_t0=120.0,
            _wake_ack_released_at=None,
            activity="wake_ack",
            act_t0=120.0,
            act_dur=2.4,
            update=Mock(),
        )
        release(pet)
        self.assertEqual(pet._wake_ack_released_at, 125.0)
        self.assertAlmostEqual(pet.act_dur, 2.4)
        pet.update.assert_called_once()
        clock.value = 130.0
        release(pet)
        self.assertEqual(pet._wake_ack_released_at, 125.0)
        pet.update.assert_called_once()

    def test_release_short_phrase_shortens_remaining_animation(self):
        release = isolate_method("Pet", "release_wake_ack", {
            "time": SimpleNamespace(monotonic=lambda: 101.0),
        })
        pet = SimpleNamespace(
            _wake_ack_t0=100.0,
            _wake_ack_released_at=None,
            activity="wake_ack",
            act_t0=100.0,
            act_dur=2.4,
            update=Mock(),
        )
        release(pet)
        self.assertAlmostEqual(pet.act_dur, 1.45)

    def test_end_capture_signal_drives_release(self):
        tree = source_tree()
        listener = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "NicholasWakeListener"
        )
        listen = next(
            node for node in listener.body
            if isinstance(node, ast.FunctionDef) and node.name == "_listen"
        )
        source = ast.unparse(listen)
        self.assertIn("finally:", source)
        self.assertIn("self.recording_finished.emit()", source)
        release = isolate_method("NicholasApp", "_on_wake_recording_finished", {})
        pet = SimpleNamespace(release_wake_ack=Mock())
        obj = SimpleNamespace(_wake_gesture_early=True, pet=pet)
        release(obj)
        pet.release_wake_ack.assert_called_once()
        obj._wake_gesture_early = False
        release(obj)
        pet.release_wake_ack.assert_called_once()

    def test_animation_does_not_expire_while_recording(self):
        tree = source_tree()
        pet = next(node for node in tree.body
                   if isinstance(node, ast.ClassDef) and node.name == "Pet")
        method = next(node for node in pet.body
                      if isinstance(node, ast.FunctionDef) and node.name == "_act")
        src = ast.unparse(method)
        self.assertIn("a == 'wake_ack'", src)
        self.assertIn("self._wake_ack_released_at", src)


if __name__ == "__main__":
    unittest.main()
