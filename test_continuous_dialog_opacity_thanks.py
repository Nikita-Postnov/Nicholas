"""Непрерывный диалог: прозрачность, повторное прослушивание, завершение «спасибо»."""
import ast
import re
import time
import types
import unittest
from pathlib import Path
from unittest.mock import Mock

SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
CHAT = next(x for x in TREE.body if isinstance(x, ast.ClassDef)
            and x.name == "NPCoreChatDialog")


def method(name, env):
    node = next(x for x in CHAT.body if isinstance(x, ast.FunctionDef) and x.name == name)
    ns = dict(env)
    exec(compile(ast.Module(body=[node], type_ignores=[]), "Nicholas.py", "exec"), ns)
    return ns[name]


def goodbye():
    node = next(x for x in TREE.body if isinstance(x, ast.FunctionDef)
                and x.name == "nicholas_voice_session_goodbye")
    ns = {"re": re}
    exec(compile(ast.Module(body=[node], type_ignores=[]), "Nicholas.py", "exec"), ns)
    return ns[node.name]


class ConversationFadeThanksTests(unittest.TestCase):
    def test_goodbye_only_when_standalone(self):
        parse = goodbye()
        for phrase in ("спасибо", "Спасибо!", "СПАСИБО.", "спасибо николас",
                       "Ник, спасибо!", "Спасибо тебе, Ник", "всё ник"):
            self.assertTrue(parse(phrase), phrase)
        for phrase in ("спасибо за статью", "найди спасибо в интернете",
                       "поищи песню спасибо", "заранее спасибо", "спасибочки",
                       "спасибо и выключи компьютер", ""):
            self.assertFalse(parse(phrase), phrase)

    def test_voice_goodbye_stops_session_and_does_not_execute(self):
        chat = types.SimpleNamespace(
            _conversation_until=time.monotonic() + 30,
            transcript=types.SimpleNamespace(appendPlainText=Mock()),
            edit=types.SimpleNamespace(clear=Mock()),
            end_continuous_session=Mock(),
            _set_conversation_dimmed=Mock())
        fn = method("_conversation_heard", {
            "nicholas_voice_session_goodbye": goodbye(), "time": time})
        self.assertTrue(fn(chat, "спасибо"))
        chat.end_continuous_session.assert_called_once_with()
        chat._set_conversation_dimmed.assert_called_once_with(True)
        chat.edit.clear.assert_called_once_with()

    def test_after_command_dims_and_restarts_microphone(self):
        scheduled = []
        chat = types.SimpleNamespace(
            _conversation_until=time.monotonic() + 5, _voice_auto=False,
            app=types.SimpleNamespace(
                state={"voice_control_enabled": True},
                wake=types.SimpleNamespace(pause=Mock(), resume=Mock())),
            isVisible=lambda: True, _set_conversation_dimmed=Mock(),
            _voice_running=False, _start_voice=Mock())
        resume = method("_resume_voice", {
            "QTimer": types.SimpleNamespace(
                singleShot=lambda ms, cb: scheduled.append((ms, cb))),
            "time": time})
        resume(chat)
        self.assertTrue(chat._voice_auto)
        self.assertGreater(chat._conversation_until, time.monotonic() + 28)
        chat._set_conversation_dimmed.assert_called_once_with(True)
        chat.app.wake.pause.assert_called_once()
        self.assertEqual(len(scheduled), 1)
        self.assertEqual(scheduled[0][0], 0)
        scheduled[0][1]()
        chat._start_voice.assert_called_once()

    def test_disabled_voice_cannot_restart(self):
        scheduled = []
        chat = types.SimpleNamespace(
            _conversation_until=time.monotonic() + 10, _voice_auto=True,
            app=types.SimpleNamespace(
                state={"voice_control_enabled": False},
                wake=types.SimpleNamespace(pause=Mock(), resume=Mock())),
            isVisible=lambda: True, _voice_running=False)
        resume = method("_resume_voice", {
            "QTimer": types.SimpleNamespace(
                singleShot=lambda ms, cb: scheduled.append(cb)),
            "time": time})
        resume(chat)
        self.assertFalse(chat._voice_auto)
        self.assertEqual(scheduled, [])

    def test_opacity_restores_on_mouse_click_and_window_reopen(self):
        sources = {node.name: ast.get_source_segment(SOURCE, node)
                   for node in CHAT.body if isinstance(node, ast.FunctionDef)}
        self.assertIn("self.setWindowOpacity(0.5 if dimmed else 1.0)",
                      sources["_set_conversation_dimmed"])
        self.assertIn("QEvent.Type.MouseButtonPress", sources["eventFilter"])
        self.assertIn("self._set_conversation_dimmed(False)", sources["mousePressEvent"])
        self.assertIn("self.transcript.viewport()", sources["__init__"])
        self.assertIn("self.edit.viewport()", sources["__init__"])
        self.assertIn("self._set_conversation_dimmed(False)", sources["showEvent"])
        self.assertIn("self._set_conversation_dimmed(False)", sources["hideEvent"])

    def test_manual_recording_enables_followup_session(self):
        handler = method("toggle_voice", {})
        chat = types.SimpleNamespace(
            app=types.SimpleNamespace(state={"voice_control_enabled": True},
                                      rem=types.SimpleNamespace(connected=True)),
            _voice_auto=False, _conversation_until=0.0,
            begin_continuous_session=Mock(), _start_voice=Mock())
        handler(chat)
        chat.begin_continuous_session.assert_called_once()
        chat._start_voice.assert_called_once()

    def test_wake_thanks_is_intercepted_before_pc_and_npcore_commands(self):
        app = next(x for x in TREE.body if isinstance(x, ast.ClassDef)
                   and x.name == "NicholasApp")
        wake = next(x for x in app.body if isinstance(x, ast.FunctionDef)
                    and x.name == "_on_wake_detected")
        fragment = ast.get_source_segment(SOURCE, wake)
        self.assertIn("nicholas_voice_session_goodbye(command)", fragment)
        self.assertIn("self.wake.resume()", fragment)
        self.assertLess(fragment.index("nicholas_voice_session_goodbye(command)"),
                        fragment.index("macro_runner ="))

    def test_idle_timeout_preserved_and_processing_not_counted(self):
        tick = ast.get_source_segment(
            SOURCE, next(node for node in CHAT.body
                         if isinstance(node, ast.FunctionDef)
                         and node.name == "_conversation_tick"))
        self.assertIn("time.monotonic() >= self._conversation_until", tick)
        self.assertIn("self._voice_request or self._voice_action", tick)
        self.assertIn("self.end_continuous_session()", tick)
        self.assertIn("QTimer.singleShot(350", tick)


if __name__ == "__main__":
    unittest.main()
