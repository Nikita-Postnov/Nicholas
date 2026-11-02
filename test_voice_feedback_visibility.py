"""Проверки обратной связи Nicholas при голосовых командах, без запуска Qt."""
import ast
import datetime as dt
import time
import unittest
from collections import deque
from pathlib import Path
from types import MethodType, SimpleNamespace

SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
APP = next(node for node in TREE.body
           if isinstance(node, ast.ClassDef) and node.name == "NicholasApp")
WAKE = next(node for node in TREE.body
            if isinstance(node, ast.ClassDef) and node.name == "NicholasWakeListener")
METHODS = {"_voice_feedback", "_on_wake_acknowledged", "_on_wake_progress", "_on_wake_recording_finished",
           "_on_wake_rejected", "_on_wake_observed"}
NODES = [node for node in APP.body
         if isinstance(node, ast.FunctionDef) and node.name in METHODS]
namespace = {"dt": dt, "time": time, "speech_duration": lambda text, style: 3.5}
exec(compile(ast.Module(body=NODES, type_ignores=[]), str(SOURCE), "exec"), namespace)


class FakeText:
    def __init__(self):
        self.text = ""
        self.lines = []

    def setText(self, message):
        self.text = message

    def appendPlainText(self, message):
        self.lines.append(message)


class FakePet:
    def __init__(self):
        self.st = {"speech": "normal"}
        self.said = deque(maxlen=10)
        self.bubble = None
        self.talk = None
        self.busy_notice = False
        self.releases = 0
        self.starts = []

    def isVisible(self):
        return True

    def _notice_live(self):
        return self.busy_notice

    def start(self, name, duration):
        self.starts.append((name, duration))

    def release_wake_ack(self):
        self.releases += 1

    def update(self):
        pass


class FakeApp:
    def __init__(self):
        self._quitting = False
        self.state = {"wake_by_name": True}
        self.wake = SimpleNamespace(paused=False, last_recognized_phrase="",
                                    last_user_phrase="", last_voice_feedback="",
                                    set_status=lambda message: None)
        self.pet = FakePet()
        self._wake_gesture_early = False
        self._npcore_chat = SimpleNamespace(isVisible=lambda: True,
                                           status=FakeText(), transcript=FakeText())
        for name in METHODS:
            setattr(self, name, MethodType(namespace[name], self))


class VoiceFeedbackTests(unittest.TestCase):
    def test_listening_then_processing_has_visible_text(self):
        app = FakeApp()
        app._on_wake_acknowledged()
        self.assertTrue(app._wake_gesture_early)
        self.assertIn("Слышу", app.pet.bubble[0])
        self.assertEqual(app.pet.starts[0][0], "wake_ack")
        app._on_wake_recording_finished()
        self.assertIn("Распознаю", app.pet.bubble[0])
        self.assertEqual(app.pet.releases, 1)
        self.assertTrue(app._npcore_chat.status.text)
        self.assertTrue(app.wake.last_voice_feedback)

    def test_live_partial_text_does_not_pollute_history(self):
        app = FakeApp()
        app._on_wake_acknowledged()
        initial_history = len(app.pet.said)
        app._on_wake_progress("открой калькулятор")
        self.assertIn("открой калькулятор", app.pet.bubble[0])
        self.assertEqual(len(app.pet.said), initial_history)
        self.assertTrue(app._wake_gesture_early)
        app._on_wake_recording_finished()

    def test_rejected_final_recognition_reports_what_was_heard(self):
        app = FakeApp()
        app._on_wake_acknowledged()
        app.wake.last_recognized_phrase = "ник открыл папку"
        app._on_wake_observed(False)
        self.assertFalse(app._wake_gesture_early)
        self.assertIn("ник открыл папку", app.pet.bubble[0])
        self.assertIn("Не удалось", app.pet.bubble[0])
        self.assertEqual(app.wake.last_user_phrase, "ник открыл папку")
        self.assertTrue(app._npcore_chat.transcript.lines)

    def test_rejected_noise_without_ack_does_not_show_alert(self):
        app = FakeApp()
        app._on_wake_observed(False)
        self.assertIsNone(app.pet.bubble)
        self.assertEqual(app.pet.releases, 0)

    def test_reminder_is_not_overwritten(self):
        app = FakeApp()
        app.pet.busy_notice = True
        app.pet.bubble = ("Напоминание", time.monotonic(), 30)
        app._voice_feedback("Слышу голос", stage="listening")
        self.assertEqual(app.pet.bubble[0], "Напоминание")
        self.assertEqual(app._npcore_chat.status.text, "Слышу голос")
        self.assertEqual(app.wake.last_voice_feedback, "Слышу голос")

    def test_new_wake_signal_and_response_paths_present(self):
        wake_source = ast.get_source_segment(SOURCE.read_text(encoding="utf-8-sig"), WAKE)
        app_source = ast.get_source_segment(SOURCE.read_text(encoding="utf-8-sig"), APP)
        self.assertIn("rejected = Signal(str)", wake_source)
        self.assertIn("progress = Signal(str)", wake_source)
        self.assertIn("self.progress.emit(", wake_source)
        self.assertIn("self.wake.progress.connect(self._on_wake_progress)", app_source)
        self.assertIn("self.rejected.emit(", wake_source)
        self.assertIn("self.wake.rejected.connect(self._on_wake_rejected)", app_source)
        self.assertIn("Что я услышал в последний раз", app_source)
        source = SOURCE.read_text(encoding="utf-8-sig")
        self.assertIn("Распознано:", source)
        self.assertIn("if self.rem.connected:\n            self._npcore_chat.begin_continuous_session()", source)
        self.assertIn("or not self.app.rem.connected", source)
        self.assertNotIn("self.self._voice_feedback", app_source)


if __name__ == "__main__":
    unittest.main()
