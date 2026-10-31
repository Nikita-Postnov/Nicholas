import ast
import json
import re
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"


def isolated_wake_helpers():
    tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"), filename=str(SOURCE))
    chosen = {"contains_nicholas_wake", "nicholas_wake_stream_result"}
    nodes = [node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name in chosen]
    if len(nodes) != len(chosen):
        raise AssertionError("Streaming wake helper missing")
    env = {"re": re, "json": json}
    code = compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])), str(SOURCE), "exec")
    exec(code, env)
    return env


class FakeRecognizer:
    def __init__(self, *, accepted=False, partial="", text="", words=None, partial_words=None):
        self.accepted = accepted
        self.partial = partial
        self.text = text
        self.words = words or []
        self.partial_words = partial_words or []
        self.received = []

    def AcceptWaveform(self, pcm):
        self.received.append(pcm)
        return self.accepted

    def PartialResult(self):
        return json.dumps({"partial": self.partial, "partial_result": self.partial_words}, ensure_ascii=False)

    def Result(self):
        return json.dumps({"text": self.text, "result": self.words}, ensure_ascii=False)


class WakeStreamingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fn = staticmethod(isolated_wake_helpers()["nicholas_wake_stream_result"])

    def test_name_detected_from_partial_before_phrase_ends(self):
        recognizer = FakeRecognizer(partial="николас", partial_words=[
            {"word": "николас", "conf": 0.98, "start": 0.2, "end": 0.72}
        ])
        result, heard = self.fn(recognizer, b"chunk")
        self.assertIsNone(result)
        self.assertTrue(heard)
        self.assertEqual(recognizer.received, [b"chunk"])

    def test_partial_name_with_command_detected_immediately(self):
        recognizer = FakeRecognizer(partial="николас открой калькулятор", partial_words=[
            {"word": "николас", "conf": 0.98, "start": 0.2, "end": 0.72}
        ])
        self.assertTrue(self.fn(recognizer, b"voice")[1])

    def test_unverified_partial_name_is_not_a_wake_event(self):
        for words in ([], [{"word": "николас"}],
                      [{"word": "николас", "conf": 0.62, "start": 0.2, "end": 0.7}]):
            with self.subTest(words=words):
                self.assertFalse(self.fn(
                    FakeRecognizer(partial="николас", partial_words=words), b"noise"
                )[1])

    def test_incomplete_or_similar_words_are_not_accepted(self):
        for phrase in ("нико", "никол", "николасовый", "николай", "никаких задач"):
            with self.subTest(phrase=phrase):
                self.assertFalse(self.fn(FakeRecognizer(partial=phrase), b"voice")[1])

    def test_completed_segment_remains_available_for_command(self):
        result, heard = self.fn(
            FakeRecognizer(
                accepted=True,
                text="николас открой калькулятор",
                words=[{"word": "николас", "start": 0.1, "end": 0.6, "conf": 0.98},
                       {"word": "открой", "start": 0.7, "end": 1.1, "conf": 0.95}],
            ),
            b"voice",
        )
        self.assertTrue(heard)
        self.assertEqual(result["text"], "николас открой калькулятор")
        self.assertEqual(result["result"][0]["word"], "николас")

    def test_unrelated_speech_has_no_acknowledgement(self):
        result, heard = self.fn(
            FakeRecognizer(accepted=True, text="что у меня на сегодня"), b"voice"
        )
        self.assertIsNotNone(result)
        self.assertFalse(heard)

    def test_audio_callback_runs_during_capture_not_after_recording(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
        capture = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_nicholas_record_microphone"
        )
        self.assertIn("on_chunk", [arg.arg for arg in capture.args.args])
        callback = [
            node for node in ast.walk(capture)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id == "on_chunk"
        ]
        self.assertEqual(len(callback), 1)

    def test_streaming_uses_short_buffers_without_changing_chat_capture(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
        capture = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "_nicholas_record_microphone"
        )
        body = ast.unparse(capture)
        self.assertIn("rate // (10 if on_chunk is not None else 4)", body)
        self.assertIn("6 if on_chunk is not None else 4", body)
        self.assertIn("50 if on_chunk is not None else 100", body)

    def test_listener_reuses_loaded_model_and_queues_early_signal(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
        listener = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "NicholasWakeListener"
        )
        listen = next(
            node for node in listener.body
            if isinstance(node, ast.FunctionDef) and node.name == "_listen"
        )
        code = ast.unparse(listen)
        self.assertIn("model = self._model", code)
        self.assertIn("self._model = model", code)
        self.assertIn("self.acknowledged.emit()", code)
        self.assertIn("on_chunk=process_audio_chunk", code)
        self.assertNotIn("source.readframes(", code)

    def test_early_and_completed_wake_do_not_restart_gesture(self):
        tree = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
        app = next(
            node for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "NicholasApp"
        )
        acknowledge = next(
            node for node in app.body
            if isinstance(node, ast.FunctionDef) and node.name == "_on_wake_acknowledged"
        )
        detected = next(
            node for node in app.body
            if isinstance(node, ast.FunctionDef) and node.name == "_on_wake_detected"
        )
        pet = SimpleNamespace(start=Mock(), update=Mock())
        wake = SimpleNamespace(paused=False)
        obj = SimpleNamespace(_quitting=False, wake=wake, _wake_gesture_early=False,
                              state={"wake_by_name": True}, pet=pet)
        # Isolate only the early acknowledgement path without starting voice workflows.
        f = compile(ast.fix_missing_locations(ast.Module(body=[acknowledge], type_ignores=[])),
                    str(SOURCE), "exec")
        env = {}
        exec(f, env)
        env["_on_wake_acknowledged"](obj)
        env["_on_wake_acknowledged"](obj)
        pet.start.assert_called_once_with("wake_ack", 2.4)
        self.assertTrue(obj._wake_gesture_early)
        source = ast.unparse(detected)
        self.assertIn("not self._wake_gesture_early", source)
        self.assertIn("self._wake_gesture_early = False", source)


if __name__ == "__main__":
    unittest.main()
