"""Проверки приватности wake-word и восстановления после временных сбоев."""
import ast
import io
import math
from pathlib import Path
import time
import unittest
import wave
from unittest.mock import Mock


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
LISTENER = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasWakeListener")


def function(name):
    return next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == name)


def method(owner, name):
    return next(n for n in owner.body if isinstance(n, ast.FunctionDef) and n.name == name)


def executable(node, globals_dict):
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "<wake-test>", "exec"), globals_dict)
    return globals_dict[node.name]


class TestWakePrivacy(unittest.TestCase):
    def setUp(self):
        self.cut = executable(function("trim_nicholas_wake_audio"),
                              {"io": io, "wave": wave, "math": math})
        memory = io.BytesIO()
        self.rate = 16000
        self.previous = b"\x11\x00" * self.rate
        self.following = b"\x33\x00" * self.rate
        with wave.open(memory, "wb") as dest:
            dest.setnchannels(1)
            dest.setsampwidth(2)
            dest.setframerate(self.rate)
            dest.writeframes(self.previous + self.following)
        self.wav = memory.getvalue()

    def test_emitted_audio_starts_after_name_not_earlier_speech(self):
        audio = self.cut(self.wav, [
            {"word": "привет", "start": 0.0, "end": 0.5},
            {"word": "николас", "start": 0.5, "end": 1.0},
            {"word": "открой", "start": 1.1, "end": 1.3},
        ])
        with wave.open(io.BytesIO(audio), "rb") as src:
            result = src.readframes(src.getnframes())
        self.assertEqual(result, self.following)
        self.assertNotIn(b"\x11\x00" * 8, result)

    def test_fallback_never_uploads_original_if_alignment_missing(self):
        for words in ([], [{"word": "николас"}],
                      [{"word": "николас", "end": -1}],
                      [{"word": "николас", "end": 99.0}],
                      [{"word": "николас", "end": float("nan")}],
                      [{"word": "привет", "end": 1.0}]):
            with self.subTest(words=words):
                self.assertEqual(self.cut(self.wav, words), b"")

    def test_vosk_uses_word_times_and_collects_all_segment_results(self):
        source = ast.unparse(method(LISTENER, "_listen"))
        self.assertIn("recognizer.SetWords(True)", source)
        self.assertIn("nicholas_wake_stream_result(recognizer, pcm)", source)
        streaming = ast.unparse(function("nicholas_wake_stream_result"))
        self.assertIn("recognizer.Result()", streaming)
        self.assertIn("recognizer.PartialResult()", streaming)
        self.assertIn("recognizer.FinalResult()", source)
        self.assertIn("words.extend(", source)
        self.assertIn("trim_nicholas_wake_audio(wav, words)", source)
        self.assertIn("self.detected.emit(command_audio, phrase)", source)
        self.assertNotIn("self.detected.emit(wav, phrase)", source)
        app = ast.unparse(method(APP, "_on_wake_detected"))
        self.assertIn("not wav", app)
        self.assertIn("self.companion.voice(wav)", app)
        self.assertLess(app.index("not wav"), app.index("self.companion.voice(wav)"))

    def test_close_event_does_not_resume_twice(self):
        chat = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                    and n.name == "NPCoreChatDialog")
        self.assertIn("wake.resume", ast.unparse(method(chat, "hideEvent")))
        self.assertNotIn("wake.resume", ast.unparse(method(chat, "closeEvent")))


class FakeWake:
    def __init__(self):
        self._fails = 0
        self._retry_at = 0.0
        self.failed = False
        self.paused = False
        self.status = ""
        self.refresh = Mock()

    def set_status(self, status):
        self.status = status

    def _reset_failures(self):
        self._fails = 0
        self._retry_at = 0
        self.failed = False


class FakeTimer:
    scheduled = []

    @staticmethod
    def singleShot(ms, fn):
        FakeTimer.scheduled.append((ms, fn))


class FakeApp:
    def __init__(self):
        self.wake = FakeWake()
        self.state = {"wake_by_name": True}
        self._quitting = False
        self.pet = Mock()
        self._wake_gesture_early = False
        self._voice_feedback = Mock()


class TestWakeErrorRecovery(unittest.TestCase):
    def setUp(self):
        FakeTimer.scheduled.clear()
        self.app = FakeApp()
        globalns = {"QTimer": FakeTimer, "time": time,
                    "log": Mock()}
        self.on_error = executable(method(APP, "_on_wake_error"), globalns)

    def test_first_error_schedules_retry_and_not_permanently_failed(self):
        self.on_error(self.app, "Микрофон занят")
        self.assertEqual(self.app.wake._fails, 1)
        self.assertFalse(self.app.wake.failed)
        self.assertEqual(FakeTimer.scheduled[0][0], 15000)
        self.assertGreater(self.app.wake._retry_at, time.monotonic())

    def test_six_consecutive_errors_continue_retry_with_capped_delay(self):
        for _ in range(6):
            self.on_error(self.app, "Микрофон занят")
        self.assertEqual(self.app.wake._fails, 6)
        self.assertFalse(self.app.wake.failed)
        self.assertEqual(len(FakeTimer.scheduled), 6)
        self.assertEqual(FakeTimer.scheduled[-1][0], 300000)
        self.assertIn("Повторная попытка", self.app.wake.status)
        self.app.wake._reset_failures()
        self.assertFalse(self.app.wake.failed)
        self.assertEqual(self.app.wake._fails, 0)

    def test_pause_suppresses_retry_after_dialog_open_or_disabled(self):
        self.app.wake.paused = True
        self.on_error(self.app, "Микрофон занят")
        self.assertEqual(self.app.wake._fails, 0)
        self.app.wake.paused = False
        self.app.state["wake_by_name"] = False
        self.on_error(self.app, "Микрофон занят")
        self.assertEqual(self.app.wake._fails, 0)
        self.assertFalse(FakeTimer.scheduled)

    def test_listener_refresh_obeys_retry_gate(self):
        code = ast.unparse(method(LISTENER, "refresh"))
        self.assertIn("time.monotonic() < self._retry_at", code)
        self.assertIn("self.failed", code)
        self.assertIn("self.installing", code)
        self.assertIn("self.worker.is_alive()", code)


if __name__ == "__main__":
    unittest.main()
