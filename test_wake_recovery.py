import ast
import io
import math
import time
import unittest
import wave
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch


SOURCE = Path(__file__).with_name("Nicholas.py")


def isolated_function(name, globals_dict):
    module = ast.parse(SOURCE.read_text(encoding="utf-8"))
    node = next(n for n in module.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name)
    namespace = dict(globals_dict)
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace[name]


class WakeRecoveryTests(unittest.TestCase):
    def test_temporary_failures_keep_retrying_without_permanent_disable(self):
        source = ast.parse(SOURCE.read_text(encoding="utf-8"))
        app_class = next(n for n in source.body if isinstance(n, ast.ClassDef) and any(
            isinstance(method, ast.FunctionDef) and method.name == "_on_wake_error"
            for method in n.body))
        handler = next(n for n in app_class.body if isinstance(n, ast.FunctionDef) and n.name == "_on_wake_error")
        namespace = {"time": time, "log": Mock(), "QTimer": SimpleNamespace(singleShot=Mock())}
        exec(compile(ast.Module(body=[handler], type_ignores=[]), str(SOURCE), "exec"), namespace)
        wake = SimpleNamespace(_fails=0, failed=False, _retry_at=0.0, paused=False, set_status=Mock(), refresh=Mock())
        pet = SimpleNamespace(release_wake_ack=Mock())
        app = SimpleNamespace(
            _quitting=False, wake=wake, state={"wake_by_name": True},
            pet=pet, _wake_gesture_early=True,
        )
        for _ in range(9):
            namespace["_on_wake_error"](app, "Микрофон занят")
        self.assertEqual(wake._fails, 9)
        self.assertFalse(app._wake_gesture_early)
        self.assertEqual(pet.release_wake_ack.call_count, 9)
        self.assertFalse(wake.failed)
        self.assertGreater(wake._retry_at, time.monotonic())
        namespace["QTimer"].singleShot.assert_called_with(300000, wake.refresh)

    def test_voice_audio_requires_wake_timestamp_and_excludes_pre_wake_frames(self):
        trim = isolated_function("trim_nicholas_wake_audio", {"math": math})
        rate = 16000
        sample = b"\x01\x00" * rate + b"\x02\x00" * rate
        buffer = io.BytesIO()
        with wave.open(buffer, "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(rate)
            output.writeframes(sample)
        original = buffer.getvalue()
        self.assertEqual(trim(original, []), b"")
        self.assertEqual(trim(original, [{"word": "николас"}]), b"")
        clipped = trim(original, [{"word": "николас", "end": 1.0}])
        with wave.open(io.BytesIO(clipped), "rb") as audio:
            self.assertEqual(audio.readframes(audio.getnframes()), b"\x02\x00" * rate)


if __name__ == "__main__":
    unittest.main()
