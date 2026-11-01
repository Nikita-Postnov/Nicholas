import ast
import re
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))


def isolated_helpers():
    names = {
        "contains_nicholas_wake", "remaining_nicholas_command",
        "nicholas_quick_local_phrase", "parse_windows_pc_command",
        "requested_window_close_target", "requested_named_window_action",
        "nicholas_speech_endpoint",
    }
    constants = {"WINDOWS_PC_PHRASES", "WINDOWS_PC_TITLES",
                 "WINDOWS_PC_CONFIRM", "WINDOW_CLOSE_NAME_FORMS"}
    nodes = []
    for node in TREE.body:
        if isinstance(node, ast.FunctionDef) and node.name in names:
            nodes.append(node)
        if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id in constants
                for target in node.targets):
            nodes.append(node)
    namespace = {"re": re}
    exec(compile(ast.fix_missing_locations(ast.Module(body=nodes, type_ignores=[])),
                 str(SOURCE), "exec"), namespace)
    return namespace


class FastVoiceEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ns = isolated_helpers()

    def test_quick_mode_only_after_a_complete_safe_local_command(self):
        eligible = self.ns["nicholas_quick_local_phrase"]
        self.assertTrue(eligible("Николас, закрой калькулятор"))
        self.assertTrue(eligible("Николас, открой калькулятор"))
        self.assertTrue(eligible("Николас, сверни хром"))
        self.assertTrue(eligible("Ник, скрой"))
        self.assertTrue(eligible("Николас, сокрой"))
        self.assertTrue(eligible("Эй Николас, закрой окно калькулятора"))
        for phrase in (
            "Николас",
            "закрой калькулятор",
            "Николас, закрой",
            "Николас, покажи просроченные задачи",
            "Николас, выключи компьютер",
            "Николас, перезагрузи ПК",
            "Николас, закрой все окна",
            "Николас, закрой калькулятор и открой браузер",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(eligible(phrase))

    def test_standard_endpoint_keeps_its_longer_silence_requirement(self):
        endpoint = self.ns["nicholas_speech_endpoint"]
        self.assertFalse(endpoint(0.0, 1.0, 1.39))
        self.assertFalse(endpoint(0.0, 1.0, 1.49))
        self.assertTrue(endpoint(0.0, 1.0, 1.50))
        self.assertFalse(endpoint(0.0, None, 10.0))

    def test_quick_endpoint_reacts_to_less_silence_but_not_hesitations(self):
        endpoint = self.ns["nicholas_speech_endpoint"]
        self.assertFalse(endpoint(0.0, 1.0, 1.37, quick=True))
        self.assertTrue(endpoint(0.0, 1.0, 1.40, quick=True))
        self.assertFalse(endpoint(0.0, 0.1, 0.72, quick=True))
        self.assertTrue(endpoint(0.0, 0.1, 0.76, quick=True))

    def test_audio_timeline_is_independent_of_vosk_processing_duration(self):
        endpoint = self.ns["nicholas_speech_endpoint"]
        audio_seconds = 1.0
        last_speech = 1.0
        for _ in range(4):
            audio_seconds += 1600 * 2 / (16000 * 2)
        self.assertTrue(endpoint(0.0, last_speech, audio_seconds, quick=True))

    def test_recorder_fast_mode_must_be_authorized_by_vosk(self):
        recorder = next(node for node in TREE.body
                        if isinstance(node, ast.FunctionDef)
                        and node.name == "_nicholas_record_microphone")
        source = ast.unparse(recorder)
        self.assertIn("fast_wake = False", source)
        self.assertIn("wake_signal = ", source)
        self.assertIn("nicholas_boost_quiet_pcm(samples, power, sensitivity)", source)
        self.assertIn("if quick_signal:", source)
        self.assertIn("verified_audio", source)
        self.assertIn("fast_wake = True", source)
        self.assertIn("audio_seconds += len(samples) / (rate * 2)", source)
        self.assertIn("quick=fast_wake", source)
        self.assertNotIn("last_speech = time.monotonic()", source)

    def test_detector_does_not_use_fast_mode_before_verified_name(self):
        listener = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                        and node.name == "NicholasWakeListener")
        method = next(node for node in listener.body
                      if isinstance(node, ast.FunctionDef) and node.name == "_listen")
        source = ast.unparse(method)
        self.assertIn("if not early_ack:", source)
        self.assertIn("return (new_speech, nicholas_quick_local_phrase(phrase_now))", source)
        self.assertIn("last_heard_phrase", source)
        self.assertIn("verified_nicholas_wake(phrase, words, min_confidence=final_minimum)", source)

    def test_diagnostics_include_voice_stage_timings(self):
        diagnostic = next(node for node in TREE.body if isinstance(node, ast.FunctionDef)
                          and node.name == "nicholas_diagnostic_lines")
        source = ast.unparse(diagnostic)
        for field in ("last_audio_capture_ms", "last_vosk_finalize_ms",
                      "last_window_action_ms"):
            self.assertIn(field, source)


if __name__ == "__main__":
    unittest.main()
