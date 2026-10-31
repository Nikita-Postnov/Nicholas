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

if __name__ == "__main__":
    unittest.main()
