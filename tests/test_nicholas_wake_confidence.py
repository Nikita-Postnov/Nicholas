import ast
import json
import math
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).resolve().parents[1] / "Nicholas.py"
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def load_helpers():
    names = {"contains_nicholas_wake", "verified_nicholas_wake",
             "nicholas_wake_stream_result", "remaining_nicholas_command"}
    nodes = [node for node in TREE.body if isinstance(node, ast.FunctionDef)
             and node.name in names]
    assert len(nodes) == len(names)
    namespace = {"re": re, "math": math, "json": json}
    module = ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[]))
    exec(compile(module, str(SOURCE), "exec"), namespace)
    return namespace


def word(confidence=0.98):
    return {"word": "николас", "start": 0.11, "end": 0.65,
            "conf": confidence}


class Recognizer:
    def __init__(self, *, partial="", partial_words=None, text=None, words=None):
        self.partial = partial
        self.partial_words = partial_words
        self.text = text
        self.words = words

    def AcceptWaveform(self, pcm):
        return self.text is not None

    def Result(self):
        return json.dumps({"text": self.text, "result": self.words},
                          ensure_ascii=False)

    def PartialResult(self):
        return json.dumps({"partial": self.partial,
                           "partial_result": self.partial_words},
                          ensure_ascii=False)


class NicholasWakeConfidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helpers = load_helpers()

    def test_plain_text_is_never_sufficient_to_raise_hand(self):
        detector = self.helpers["nicholas_wake_stream_result"]
        self.assertFalse(detector(Recognizer(partial="николас"), b"noise")[1])
        self.assertFalse(detector(Recognizer(text="николас", words=[]), b"noise")[1])
        self.assertFalse(detector(Recognizer(text="николас", words=None), b"noise")[1])

    def test_low_confidence_name_cannot_activate_early_or_final(self):
        detector = self.helpers["nicholas_wake_stream_result"]
        for score in (0.0, 0.60, 0.85, float("nan"), 1.1):
            with self.subTest(score=score):
                self.assertFalse(detector(
                    Recognizer(partial="николас", partial_words=[word(score)]),
                    b"noise",
                )[1])
        for score in (0.0, 0.50, 0.80):
            with self.subTest(score=score):
                self.assertFalse(detector(
                    Recognizer(text="николас", words=[word(score)]),
                    b"noise",
                )[1])

    def test_high_confidence_can_acknowledge_first_word_while_command_continues(self):
        detector = self.helpers["nicholas_wake_stream_result"]
        result, heard = detector(
            Recognizer(partial="николас открой калькулятор",
                       partial_words=[word(0.98),
                                      {"word": "открой", "conf": 0.92,
                                       "start": 0.68, "end": 1.05}]),
            b"speech",
        )
        self.assertIsNone(result)
        self.assertTrue(heard)
        result, heard = detector(
            Recognizer(text="николас открой калькулятор", words=[word(0.96)]),
            b"speech",
        )
        self.assertEqual(result["text"], "николас открой калькулятор")
        self.assertTrue(heard)

    def test_wrong_name_and_names_in_background_do_not_activate(self):
        verify = self.helpers["verified_nicholas_wake"]
        for text in ("николай", "поговорим о николасе",
                     "привет николас", "николасов", "открой калькулятор"):
            with self.subTest(text=text):
                self.assertFalse(verify(text, [word()]))
        self.assertFalse(verify("николас", [
            {"word": "привет", "start": 0.0, "end": 0.1, "conf": 1.0},
            word()
        ]))
        self.assertTrue(verify("эй николас", [
            {"word": "эй", "start": 0.0, "end": 0.1, "conf": 0.98}, word()
        ]))

    def test_missing_or_invalid_acoustic_timing_does_not_activate(self):
        verify = self.helpers["verified_nicholas_wake"]
        examples = [
            {"word": "николас", "conf": 0.99},
            {"word": "николас", "conf": 0.99, "start": 1, "end": 0},
            {"word": "николас", "conf": 0.99, "start": 0.0, "end": 0.02},
            {"word": "николас", "conf": 0.99, "start": 0.0, "end": 5.0},
            {"word": "николас", "conf": 0.99, "start": float("nan"), "end": 0.8},
        ]
        for entry in examples:
            with self.subTest(entry=entry):
                self.assertFalse(verify("николас", [entry]))

    def test_nicholas_does_not_reawaken_from_own_voice_when_chat_is_open(self):
        speaker = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                       and node.name == "NicholasSpeech")
        speak = next(node for node in speaker.body if isinstance(node, ast.FunctionDef)
                     and node.name == "speak")
        source = ast.unparse(speak)
        self.assertIn("if wake is not None and (not wake.paused)", source)
        self.assertNotIn("chat is None and (not wake.paused)", source)
        self.assertIn("wake.pause()", source)
        self.assertIn("self.wake_paused = True", source)

    def test_audio_pipeline_requires_verified_name_before_activating(self):
        wake = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                    and node.name == "NicholasWakeListener")
        listen = next(node for node in wake.body if isinstance(node, ast.FunctionDef)
                      and node.name == "_listen")
        source = ast.unparse(listen)
        self.assertIn("recognizer.SetPartialWords(True)", source)
        self.assertIn("verified_nicholas_wake(phrase, words, min_confidence=final_minimum)", source)
        self.assertIn("evidence.observe(", source)
        self.assertLess(source.index("verified_nicholas_wake(phrase, words, min_confidence=final_minimum)"),
                        source.index("self.detected.emit(command_audio, phrase)"))


if __name__ == "__main__":
    unittest.main()
