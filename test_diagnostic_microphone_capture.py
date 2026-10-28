import ast
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace

SOURCE = Path(__file__).with_name("Nicholas.py")


def load_probe(is_windows, timer):
    tree = ast.parse(SOURCE.read_text(encoding="utf-8"))
    node = next(item for item in tree.body if isinstance(item, ast.FunctionDef)
                and item.name == "probe_nicholas_microphone_capture")
    namespace = {"IS_WIN": is_windows,
                 "threading": SimpleNamespace(Event=threading.Event, Timer=timer),
                 "_nicholas_record_microphone": lambda stop: b""}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(SOURCE), "exec"), namespace)
    return namespace["probe_nicholas_microphone_capture"]


class ImmediateTimer:
    def __init__(self, seconds, callback):
        self.callback = callback
        self.daemon = False
        self.cancelled = False

    def start(self):
        self.callback()

    def cancel(self):
        self.cancelled = True


class MicrophoneCaptureDiagnosticsTests(unittest.TestCase):
    def test_non_windows_does_not_touch_recorder(self):
        probe = load_probe(False, ImmediateTimer)
        self.assertIn("Windows", probe(lambda stop: self.fail("must not record")))

    def test_success_discards_audio_and_stops_event(self):
        probe = load_probe(True, ImmediateTimer)
        seen = []
        def recorder(stop):
            seen.append(stop.is_set())
            return b"private audio"
        self.assertIn("успешно", probe(recorder))
        self.assertEqual(seen, [True])

    def test_recording_error_is_sanitized(self):
        probe = load_probe(True, ImmediateTimer)
        def recorder(stop):
            raise OSError("C:\\private\\file\\device")
        result = probe(recorder)
        self.assertIn("Не удалось открыть", result)
        self.assertNotIn("private", result)


if __name__ == "__main__":
    unittest.main()
