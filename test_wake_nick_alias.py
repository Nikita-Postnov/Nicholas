import ast
import io
import json
import math
import re
import unittest
import wave
from pathlib import Path

from voice_session import VoiceSession
from voice_session_routing import classify_voice_turn

SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def wake_helpers():
    names = {
        "contains_nicholas_wake",
        "remaining_nicholas_command",
        "verified_nicholas_wake",
        "nicholas_partial_command_ready",
        "nicholas_wake_stream_result",
        "trim_nicholas_wake_audio",
    }
    nodes = [item for item in TREE.body
             if isinstance(item, ast.FunctionDef) and item.name in names]
    env = {"re": re, "math": math, "json": json}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(SOURCE), "exec"), env)
    return env


def acoustic_word(name, confidence, start=0.12, end=0.44):
    return {"word": name, "conf": confidence, "start": start, "end": end}


class NickWakeAliasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.api = wake_helpers()

    def test_full_name_and_short_name_share_wake_prefix(self):
        detector = self.api["contains_nicholas_wake"]
        remaining = self.api["remaining_nicholas_command"]
        for name in ("Ник", "Николас"):
            for phrase in (name, name + "!", "Эй, " + name):
                with self.subTest(phrase=phrase):
                    self.assertTrue(detector(phrase))
                    self.assertEqual(remaining(phrase), "")
            for phrase in (name + ", открой калькулятор",
                           "Слушай, " + name + ", открой калькулятор"):
                with self.subTest(phrase=phrase):
                    self.assertTrue(detector(phrase))
                    self.assertEqual(remaining(phrase), "открой калькулятор")

    def test_no_prefix_matching_inside_other_words(self):
        detector = self.api["contains_nicholas_wake"]
        remaining = self.api["remaining_nicholas_command"]
        for phrase in ("Никита, открой калькулятор",
                       "Николай, открой калькулятор",
                       "Ники, открой калькулятор",
                       "Никому не говори",
                       "Уникальная задача",
                       "Привет, Ник",
                       "Я сказал ник",
                       "Николасов"):
            with self.subTest(phrase=phrase):
                self.assertFalse(detector(phrase))
                self.assertEqual(remaining(phrase), "")

    def test_short_name_requires_stronger_acoustic_evidence(self):
        verified = self.api["verified_nicholas_wake"]
        for score in (0.89, 0.92, 0.95):
            self.assertFalse(verified("ник открой калькулятор",
                                      [acoustic_word("ник", score)]))
        self.assertTrue(verified("ник открой калькулятор",
                                 [acoustic_word("ник", 0.97)]))
        self.assertFalse(verified("ник", [acoustic_word("ник", 0.97)]))
        self.assertTrue(verified("ник", [acoustic_word("ник", 0.99)]))
        self.assertTrue(verified("николас открой калькулятор",
                                 [acoustic_word("николас", 0.91)]))
        self.assertFalse(verified("николас открой калькулятор",
                                  [acoustic_word("ник", 1.0)]))
        self.assertFalse(verified("ник открой калькулятор",
                                  [acoustic_word("николас", 1.0)]))

    def test_partial_nick_requires_real_command_word(self):
        ready = self.api["nicholas_partial_command_ready"]
        wake = acoustic_word("ник", 0.99)
        command = acoustic_word("открой", 0.95, start=0.48, end=0.88)
        self.assertFalse(ready("ник", [wake]))
        self.assertFalse(ready("ник открой", [wake]))
        self.assertTrue(ready("ник открой", [wake, command]))
        self.assertFalse(ready("ник открой", [wake, dict(command, conf=0.85)]))
        self.assertFalse(ready("ник открой", [wake, dict(command, start=2.5)]))
        self.assertFalse(ready("ник открой", [wake, dict(command, word="закрой")]))

    def test_stream_final_nick_and_nicholas(self):
        classifier = self.api["nicholas_wake_stream_result"]

        class Recognizer:
            def __init__(self, phrase, name, score):
                self.phrase, self.name, self.score = phrase, name, score

            def AcceptWaveform(self, _):
                return True

            def Result(self):
                return json.dumps({"text": self.phrase,
                                   "result": [acoustic_word(self.name, self.score)]},
                                  ensure_ascii=False)

        self.assertTrue(classifier(Recognizer("ник открой калькулятор", "ник", 0.97), b"pcm")[1])
        self.assertFalse(classifier(Recognizer("ник открой калькулятор", "ник", 0.94), b"pcm")[1])
        self.assertTrue(classifier(Recognizer("николас открой калькулятор", "николас", 0.92), b"pcm")[1])

    def test_audio_after_nick_wake_is_trimmed_correctly(self):
        raw = b"\x01\x00" * 16000 + b"\x02\x00" * 16000
        memory = io.BytesIO()
        with wave.open(memory, "wb") as stream:
            stream.setnchannels(1)
            stream.setsampwidth(2)
            stream.setframerate(16000)
            stream.writeframes(raw)
        wav = self.api["trim_nicholas_wake_audio"](
            memory.getvalue(), [{"word": "ник", "end": 1.0}])
        with wave.open(io.BytesIO(wav), "rb") as stream:
            self.assertEqual(stream.readframes(stream.getnframes()), b"\x02\x00" * 16000)

    def test_local_commands_and_program_names_strip_both_wake_names(self):
        methods = {}
        for name in ("parse_windows_pc_command", "requested_program_target"):
            node = next(item for item in TREE.body if isinstance(item, ast.FunctionDef)
                        and item.name == name)
            scope = {
                "re": re,
                "WINDOWS_PC_PHRASES": {"calculator": {"открой калькулятор"}},
                "normalize_voice_aliases": lambda _: {},
            }
            exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                         str(SOURCE), "exec"), scope)
            methods[name] = scope[name]
        for name in ("Ник", "Николас"):
            with self.subTest(name=name):
                self.assertEqual(
                    methods["parse_windows_pc_command"](
                        name + ", открой калькулятор"), "calculator")
                self.assertEqual(
                    methods["requested_program_target"](
                        name + ", открой Гугл Хром"), "гугл хром")
        self.assertIsNone(methods["parse_windows_pc_command"](
            "Никита, открой калькулятор"))

    def test_conversation_handles_nick_alias(self):
        session = VoiceSession()
        phrase = classify_voice_turn("Ник, открой калькулятор", session, 10, has_wake=True)
        self.assertEqual(phrase.kind, "command")
        self.assertEqual(phrase.command, "открой калькулятор")
        self.assertEqual(classify_voice_turn("Спасибо, Ник!", session, 11).kind, "close")
        self.assertFalse(session.active)
        other = VoiceSession()
        self.assertEqual(classify_voice_turn("Ник!", other, 10, has_wake=True).kind, "listen")
        self.assertEqual(classify_voice_turn("открой калькулятор", other, 11).kind, "command")

    def test_dialog_exit_accepts_both_names(self):
        cls = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                   and node.name == "NPCoreChatDialog")
        handler = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                       and node.name == "_conversation_heard")
        code = ast.unparse(handler)
        for phrase in ("спасибо ник", "спасибо николас", "все ник", "все николас"):
            self.assertIn(phrase, code)


if __name__ == "__main__":
    unittest.main()
