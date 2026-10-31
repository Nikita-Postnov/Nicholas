import ast
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


def get_function(name, env):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))
    node = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    )
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    exec(compile(module, str(SOURCE), "exec"), env)
    return env[name]


def get_class(name, env):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))
    node = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == name
    )
    module = ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[]))
    exec(compile(module, str(SOURCE), "exec"), env)
    return env[name]


def get_method_source(class_name, method_name):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))
    owner = next(
        node for node in tree.body
        if isinstance(node, ast.ClassDef) and node.name == class_name
    )
    method = next(
        node for node in owner.body
        if isinstance(node, ast.FunctionDef) and node.name == method_name
    )
    return ast.unparse(method)


class StrictWakeGatingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = {"re": re}
        cls.has_wake = staticmethod(get_function("contains_nicholas_wake", cls.env))
        cls.command = staticmethod(get_function("remaining_nicholas_command", cls.env))
        cls.evidence = staticmethod(get_class("WakeWordEvidence", {}))

    def test_explicit_name_at_utterance_start(self):
        for spoken in (
            "Николас",
            "Николас, открой калькулятор",
            "Эй, Николас, покажи задачи",
            "Слушай Николас, открой окно",
        ):
            with self.subTest(spoken=spoken):
                self.assertTrue(self.has_wake(spoken))

    def test_wake_not_in_middle_or_wrong_name(self):
        for spoken in (
            "хочу узнать про Николаса",
            "он сказал николас, наверное",
            "вчера николас помог",
            "Николай, закрой калькулятор",
            "Никола, открой браузер",
            "николасовый",
            "Привет Николас",
            "открой калькулятор",
            "покажи просроченные задачи",
            "никогда",
        ):
            with self.subTest(spoken=spoken):
                self.assertFalse(self.has_wake(spoken))

    def test_only_after_name_is_a_command(self):
        self.assertEqual(self.command("Николас, закрой калькулятор"), "закрой калькулятор")
        self.assertEqual(self.command("Эй, Николас, открой Chrome"), "открой Chrome")
        self.assertEqual(self.command("открой калькулятор"), "")
        self.assertEqual(self.command("мне сказали Николас, открой Chrome"), "")

    def test_one_unstable_partial_does_not_raise_hand(self):
        evidence = self.evidence()
        self.assertFalse(evidence.observe(True, 1.0))
        self.assertFalse(evidence.observe(False, 1.1))
        self.assertFalse(evidence.observe(True, 1.2))
        self.assertFalse(evidence.confirmed)

    def test_stable_partial_confirmation_has_minimum_duration(self):
        evidence = self.evidence()
        self.assertFalse(evidence.observe(True, 10.00))
        self.assertFalse(evidence.observe(True, 10.10))
        self.assertFalse(evidence.observe(True, 10.15))
        self.assertTrue(evidence.observe(True, 10.25))
        self.assertFalse(evidence.observe(True, 10.35))
        self.assertTrue(evidence.confirmed)

    def test_interrupted_partial_restarts_confirmation(self):
        evidence = self.evidence()
        evidence.observe(True, 10.0)
        evidence.observe(True, 10.1)
        evidence.observe(False, 10.2)
        self.assertFalse(evidence.observe(True, 10.3))
        self.assertFalse(evidence.observe(True, 10.4))
        self.assertTrue(evidence.observe(True, 10.5))

    def test_final_recognition_confirms_name(self):
        evidence = self.evidence()
        self.assertTrue(evidence.observe(True, 2.0, final=True))
        self.assertFalse(evidence.observe(True, 2.1, final=True))

    def test_background_listener_requires_name_not_old_followup(self):
        source = get_method_source("NicholasWakeListener", "_listen")
        self.assertIn("evidence.observe(", source)
        self.assertIn("if not heard_name:", source)
        self.assertIn("self.observed.emit(heard_name)", source)
        self.assertNotIn("followup_deadline", source)
        self.assertNotIn('никола|николай', source)
        self.assertIn("trim_nicholas_wake_audio(wav, words)", source)
        self.assertIn("self.detected.emit(command_audio, phrase)", source)

    def test_open_chat_manual_does_not_turn_on_microphone(self):
        show = get_method_source("NPCoreChatDialog", "showEvent")
        self.assertIn("self._voice_auto = False", show)
        self.assertNotIn("self._start_voice", show)
        self.assertNotIn("singleShot", show)

    def test_idle_chat_keeps_passive_wake_detection(self):
        show = get_method_source("NPCoreChatDialog", "showEvent")
        refresh = get_method_source("NicholasWakeListener", "refresh")
        start_voice = get_method_source("NPCoreChatDialog", "_start_voice")
        captured = get_method_source("NPCoreChatDialog", "_voice_captured")
        self.assertNotIn("self.app.wake.pause()", show)
        self.assertIn("chat._voice_auto or chat._voice_running", refresh)
        self.assertIn("self.app.wake.pause()", start_voice)
        self.assertIn("self.app.wake.resume()", captured)

    def test_voice_capture_is_one_shot_even_when_auto_mode_was_enabled(self):
        code = get_method_source("NPCoreChatDialog", "_voice_captured")
        self.assertIn("self._voice_auto = False", code)
        self.assertIn("self.app.wake.resume()", code)
        self.assertLess(
            code.index("self._voice_auto = False"),
            code.index("self.app.companion.voice(wav)")
        )

    def test_completed_request_does_not_restart_microphone(self):
        code = get_method_source("NPCoreChatDialog", "_resume_voice")
        self.assertIn("self._voice_auto = False", code)
        self.assertIn("self.app.wake.resume()", code)
        self.assertNotIn("self._start_voice", code)
        self.assertNotIn("singleShot", code)

    def test_manual_arming_remains_available(self):
        code = get_method_source("NPCoreChatDialog", "toggle_voice")
        self.assertIn("self._start_voice()", code)
        self.assertIn("self._voice_auto = True", code)

    def test_only_explicit_wake_arms_chat_for_voice(self):
        arm = get_method_source("NPCoreChatDialog", "activate_voice_after_wake")
        wake = get_method_source("NicholasApp", "_on_wake_detected")
        self.assertIn("self._voice_auto = True", arm)
        self.assertIn("dlg.activate_voice_after_wake()", wake)
        self.assertIn("if not command:", wake)


if __name__ == "__main__":
    unittest.main()
