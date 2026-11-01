import ast
import math
import unittest
from pathlib import Path

TREE = ast.parse(Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig"))
NODE = next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
            and n.name == "nicholas_has_enough_voiced_audio")
scope = {"math": math}
exec(compile(ast.fix_missing_locations(ast.Module(body=[NODE], type_ignores=[])),
             "Nicholas.py", "exec"), scope)
gate = scope["nicholas_has_enough_voiced_audio"]

class VoiceEnergyGateTests(unittest.TestCase):
    def test_reject_short_noise_bursts(self):
        for value in (0, 0.1, 0.249, float("nan"), float("inf"), -1):
            self.assertFalse(gate(value), value)

    def test_accept_voiced_recordings(self):
        self.assertTrue(gate(0.25))
        self.assertTrue(gate(0.5))

    def test_wake_word_capture_is_exempt(self):
        fn = next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
                  and n.name == "_nicholas_record_microphone")
        body = ast.unparse(fn)
        self.assertIn("on_chunk is None and (not nicholas_has_enough_voiced_audio(voiced_seconds))", body)


class QuietWakeSensitivityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import array as array_mod
        nodes = [node for node in TREE.body
                 if isinstance(node, ast.FunctionDef) and node.name in (
                     "nicholas_voice_threshold", "nicholas_boost_quiet_pcm")]
        cls.ns = {"math": math, "array_mod": array_mod}
        exec(compile(ast.fix_missing_locations(
            ast.Module(body=nodes, type_ignores=[])), "Nicholas.py", "exec"), cls.ns)
        cls.array_mod = array_mod

    def test_existing_normal_high_levels_are_much_more_sensitive(self):
        threshold = self.ns["nicholas_voice_threshold"]
        self.assertLess(threshold(65, "normal"), 200)
        self.assertLess(threshold(65, "high"), threshold(65, "normal"))
        self.assertLess(threshold(65, "maximum"), threshold(65, "high"))
        self.assertGreater(threshold(65, "low"), threshold(65, "normal"))

    def test_adaptive_threshold_increases_with_background_noise(self):
        threshold = self.ns["nicholas_voice_threshold"]
        for level in ("maximum", "high", "normal", "low"):
            self.assertGreaterEqual(threshold(400, level), threshold(35, level))
            self.assertGreater(threshold(35, level), 0)
            self.assertLessEqual(threshold(400, level), 2000)
        self.assertEqual(threshold(65, "typo"), threshold(65, "normal"))
        self.assertEqual(threshold(float("nan"), "maximum"),
                         threshold(65, "maximum"))

    def test_quiet_wake_pcm_is_amplified_without_changing_duration(self):
        boost = self.ns["nicholas_boost_quiet_pcm"]
        pcm = self.array_mod.array("h", [90] * 1600).tobytes()
        magnitudes = {}
        for level in ("low", "normal", "high", "maximum"):
            result = boost(pcm, 90.0, level)
            self.assertEqual(len(result), len(pcm))
            magnitudes[level] = self.array_mod.array("h", result)[0]
        self.assertEqual(magnitudes["low"], 90)
        self.assertEqual(magnitudes["normal"], 180)
        self.assertEqual(magnitudes["high"], 270)
        self.assertEqual(magnitudes["maximum"], 360)

    def test_silence_loud_input_and_clipping_are_safe(self):
        boost = self.ns["nicholas_boost_quiet_pcm"]
        loud = self.array_mod.array("h", [32000, -32000]).tobytes()
        self.assertEqual(boost(loud, 2000, "maximum"), loud)
        self.assertEqual(boost(loud, 0.0, "maximum"), loud)
        self.assertEqual(boost(loud, float("nan"), "maximum"), loud)
        clipped = self.array_mod.array("h", boost(loud, 90, "maximum"))
        self.assertEqual(list(clipped), [32767, -32768])

    def test_listener_uses_normalized_audio_but_keeps_strict_wake_verification(self):
        wake = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
                    and n.name == "NicholasWakeListener")
        listen = next(n for n in wake.body if isinstance(n, ast.FunctionDef)
                      and n.name == "_listen")
        listen_code = ast.unparse(listen)
        capture = next(n for n in TREE.body if isinstance(n, ast.FunctionDef)
                       and n.name == "_nicholas_record_microphone")
        capture_code = ast.unparse(capture)
        self.assertIn("nicholas_boost_quiet_pcm(samples, power, sensitivity)", capture_code)
        self.assertIn("if power > threshold or verified_audio:", capture_code)
        self.assertIn("new_speech", listen_code)
        self.assertIn("verified_nicholas_wake(phrase, words, min_confidence=final_minimum)", listen_code)
        self.assertIn("self.detected.emit(command_audio, phrase)", listen_code)
        self.assertIn("on_chunk is None and (not nicholas_has_enough_voiced_audio(voiced_seconds))",
                      capture_code)


if __name__ == "__main__":
    unittest.main()
