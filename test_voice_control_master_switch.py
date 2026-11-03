"""Регрессии полного отключения доступа Николаса к микрофону."""
import ast
import json
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import Mock


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def method(class_name, name, namespace):
    cls = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
               and node.name == class_name)
    fn = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
              and node.name == name)
    scope = dict(namespace)
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "Nicholas.py", "exec"), scope)
    return scope[name]


class VoiceDisabledTests(unittest.TestCase):
    def test_refresh_does_not_open_microphone_with_voice_off(self):
        refresh = method("NicholasWakeListener", "refresh", {})
        wake = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"voice_control_enabled": False,
                                              "wake_by_name": True}, _npcore_chat=None),
            stop=Mock(), set_status=Mock(), paused=False)
        refresh(wake)
        wake.stop.assert_called_once()
        wake.set_status.assert_called_with("Голосовое управление выключено")

    def test_resume_does_not_schedule_listener(self):
        calls = []
        resume = method("NicholasWakeListener", "resume", {
            "QTimer": types.SimpleNamespace(singleShot=lambda *args: calls.append(args))
        })
        wake = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"voice_control_enabled": False}),
            pause=Mock(), set_status=Mock())
        resume(wake)
        wake.pause.assert_called_once()
        self.assertEqual(calls, [])

    def test_turning_off_cancels_wake_chat_and_saved_setting(self):
        saved = []
        toggle = method("NicholasApp", "_toggle_voice_control",
                        {"save_state": lambda state: saved.append(dict(state))})
        chat = types.SimpleNamespace(
            _conversation_until=1.0, end_continuous_session=Mock(),
            _voice_auto=True, _voice_running=True,
            microphone=types.SimpleNamespace(stop=Mock()),
            mic_button=types.SimpleNamespace(setEnabled=Mock(), setText=Mock()),
            status=types.SimpleNamespace(setText=Mock()))
        app = types.SimpleNamespace(
            state={"voice_control_enabled": True}, _npcore_chat=chat,
            wake=types.SimpleNamespace(pause=Mock(), set_status=Mock()),
            pet=types.SimpleNamespace(release_wake_ack=Mock()),
            _wake_gesture_early=True)
        toggle(app, False)
        self.assertFalse(app.state["voice_control_enabled"])
        self.assertFalse(saved[-1]["voice_control_enabled"])
        app.wake.pause.assert_called_once()
        chat.end_continuous_session.assert_called_once()
        chat.microphone.stop.assert_called_once_with(cancel=True)
        chat.mic_button.setEnabled.assert_called_once_with(False)
        self.assertFalse(chat._voice_auto)
        self.assertFalse(chat._voice_running)

    def test_voice_button_refuses_mic_when_disabled(self):
        handler = method("NPCoreChatDialog", "toggle_voice", {})
        chat = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"voice_control_enabled": False}),
            _voice_auto=True, _start_voice=Mock(),
            mic_button=types.SimpleNamespace(setEnabled=Mock()),
            status=types.SimpleNamespace(setText=Mock()))
        handler(chat)
        chat._start_voice.assert_not_called()
        chat.mic_button.setEnabled.assert_called_once_with(False)

    def test_deferred_capture_refuses_mic_when_disabled(self):
        handler = method("NPCoreChatDialog", "_start_voice", {})
        chat = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"voice_control_enabled": False}),
            _voice_auto=True, microphone=types.SimpleNamespace(start=Mock()),
            mic_button=types.SimpleNamespace(setEnabled=Mock()),
            status=types.SimpleNamespace(setText=Mock()))
        handler(chat)
        chat.microphone.start.assert_not_called()

    def test_continuous_session_and_diagnostics_do_not_capture(self):
        begin = method("NPCoreChatDialog", "begin_continuous_session", {})
        chat = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"voice_control_enabled": False}),
            _conversation_generation=2, _conversation_until=0.0)
        begin(chat)
        self.assertEqual(chat._conversation_generation, 2)
        self.assertEqual(chat._conversation_until, 0.0)
        diag = method("NicholasDiagnosticsDialog", "check_microphone", {})
        probe = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"voice_control_enabled": False}),
            _probe_messages={}, refresh_report=Mock(), _start_probe=Mock())
        diag(probe)
        probe._start_probe.assert_not_called()
        self.assertIn("не открывался", probe._probe_messages["Проверка микрофона"])

    def test_option_is_persistent_and_visible(self):
        self.assertIn('"voice_control_enabled": True', SOURCE)
        self.assertIn('voice_control_action = behavior.addAction("🎙 Голосовое управление (микрофон)")', SOURCE)
        self.assertIn('voice_control_action.toggled.connect(self._toggle_voice_control)', SOURCE)
        self.assertIn('self.wake.pause()', SOURCE)
        self.assertIn('chat.microphone.stop(cancel=True)', SOURCE)


if __name__ == "__main__":
    unittest.main()
