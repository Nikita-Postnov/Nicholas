import ast
import json
import math
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def helpers():
    names = {"contains_nicholas_wake", "remaining_nicholas_command",
             "nicholas_partial_command_ready", "verified_nicholas_wake",
             "nicholas_wake_stream_result"}
    nodes = [node for node in TREE.body if isinstance(node, ast.FunctionDef)
             and node.name in names]
    self_globals = {"re": re, "math": math, "json": json}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(SOURCE), "exec"), self_globals)
    return self_globals


class PartialWakeGateTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ns = helpers()

    def test_partial_name_alone_does_not_raise_hand(self):
        ready = self.ns["nicholas_partial_command_ready"]
        wake = {"word": "николас", "conf": 0.99, "start": 0.12, "end": 0.64}
        self.assertFalse(ready("николас", [wake]))
        self.assertFalse(ready("николас, закрой", [wake]))
        self.assertFalse(ready("открой калькулятор", [wake]))
        self.assertFalse(ready("николас закрой калькулятор", []))

    def test_partial_name_and_confirmed_command_word_allow_fast_response(self):
        ready = self.ns["nicholas_partial_command_ready"]
        words = [
            {"word": "николас", "conf": 0.98, "start": 0.1, "end": 0.62},
            {"word": "закрой", "conf": 0.93, "start": 0.7, "end": 1.06},
        ]
        self.assertTrue(ready("николас закрой", words))
        self.assertTrue(ready("николас закрой калькулятор", words))

    def test_partial_word_mismatch_and_low_confidence_cannot_raise_hand(self):
        ready = self.ns["nicholas_partial_command_ready"]
        wake = {"word": "николас", "conf": 0.98, "start": 0.1, "end": 0.62}
        base = {"word": "закрой", "conf": 0.93, "start": 0.7, "end": 1.06}
        for candidate in (
            dict(base, conf=0.6),
            dict(base, word="открой"),
            dict(base, start=None),
            dict(base, end=0.68),
            dict(base, conf=float("nan")),
            {"word": "закрой"},
        ):
            with self.subTest(candidate=candidate):
                self.assertFalse(ready("николас закрой калькулятор", [wake, candidate]))

    def test_command_word_must_follow_wake_in_same_utterance(self):
        ready = self.ns["nicholas_partial_command_ready"]
        wake = {"word": "николас", "conf": 0.98, "start": 0.1, "end": 0.62}
        command = {"word": "закрой", "conf": 0.96, "start": 0.7, "end": 1.05}
        self.assertTrue(ready("николас закрой", [wake, command]))
        for incorrect in (
            dict(command, start=0.60),
            dict(command, start=2.5, end=2.8),
            dict(wake, end=None),
            dict(wake, end=float("nan")),
        ):
            with self.subTest(incorrect=incorrect):
                words = [wake, incorrect] if incorrect.get("word") == "закрой" else [incorrect, command]
                self.assertFalse(ready("николас закрой", words))

    def test_final_name_requires_stricter_acoustic_confirmation(self):
        detector = self.ns["nicholas_wake_stream_result"]
        class Recognizer:
            def __init__(self, phrase, confidence):
                self.phrase, self.confidence = phrase, confidence
            def AcceptWaveform(self, pcm):
                return True
            def Result(self):
                return json.dumps({
                    "text": self.phrase,
                    "result": [{"word": "николас", "conf": self.confidence,
                                "start": 0.12, "end": 0.65}],
                }, ensure_ascii=False)
        for score in (0.87, 0.91, 0.94):
            self.assertFalse(detector(Recognizer("николас", score), b"pcm")[1])
        self.assertTrue(detector(Recognizer("николас", 0.98), b"pcm")[1])
        self.assertTrue(detector(Recognizer("николас открой калькулятор", 0.92), b"pcm")[1])
        self.assertFalse(detector(Recognizer("николас открой калькулятор", 0.88), b"pcm")[1])

    def test_listener_requires_command_evidence_before_early_hand(self):
        owner = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                     and n.name == "NicholasWakeListener")
        listen = next(n for n in owner.body if isinstance(n, ast.FunctionDef)
                      and n.name == "_listen")
        code = ast.unparse(listen)
        self.assertIn("nicholas_partial_command_ready(", code)
        self.assertIn("heard_name and partial_ready", code)
        self.assertIn("self.acknowledged.emit()", code)
        self.assertLess(code.index("heard_name and partial_ready"),
                        code.index("self.acknowledged.emit()"))

    def test_gesture_diagnostics_store_precise_trigger(self):
        listener = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                        and n.name == "NicholasWakeListener")
        initializer = ast.unparse(next(n for n in listener.body
                                 if isinstance(n, ast.FunctionDef) and n.name == "__init__"))
        self.assertIn("last_wake_ack_phrase", initializer)
        self.assertIn("last_wake_ack_origin", initializer)
        report = ast.unparse(next(n for n in TREE.body
                             if isinstance(n, ast.FunctionDef) and n.name == "nicholas_diagnostic_lines"))
        self.assertIn("Основание последнего жеста", report)
        self.assertIn("Фраза, вызвавшая жест", report)


if __name__ == "__main__":
    unittest.main()
