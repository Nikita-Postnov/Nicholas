import ast
import pathlib
import unittest
from unittest.mock import Mock

ROOT = pathlib.Path(__file__).resolve().parents[1]


def retry_method():
    tree = ast.parse((ROOT / "Nicholas.py").read_text(encoding="utf-8-sig"))
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef) and
               any(isinstance(child, ast.FunctionDef) and child.name == "_on_wake_error"
                   for child in node.body))
    method = next(node for node in cls.body if isinstance(node, ast.FunctionDef)
                  and node.name == "_on_wake_error")
    namespace = {"time": Mock(monotonic=lambda: 1000.0), "log": Mock()}
    timer = Mock()
    namespace["QTimer"] = Mock(singleShot=timer)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[])),
                 str(ROOT / "Nicholas.py"), "exec"), namespace)
    return namespace["_on_wake_error"], timer


class VoiceRetryTests(unittest.TestCase):
    def test_exponential_recovery_without_permanent_failure(self):
        handler, timer = retry_method()
        wake = Mock()
        wake._fails = 0
        wake.paused = False
        wake.failed = False
        app = Mock()
        app._quitting = False
        app.wake = wake
        app.state = {"wake_by_name": True}
        for index, seconds in enumerate((15, 30, 60, 120, 240, 300, 300), start=1):
            with self.subTest(attempt=index):
                handler(app, "Микрофон занят")
                self.assertEqual(wake._fails, index)
                self.assertEqual(wake._retry_at, 1000.0 + seconds)
                self.assertFalse(wake.failed)
                timer.assert_called_with(seconds * 1000, wake.refresh)

    def test_no_retry_after_user_disables_listening(self):
        handler, timer = retry_method()
        app = Mock()
        app._quitting = False
        app.wake.paused = False
        app.wake._fails = 0
        app.state = {"wake_by_name": False}
        handler(app, "Ошибка")
        timer.assert_not_called()
        self.assertEqual(app.wake._fails, 0)


if __name__ == "__main__":
    unittest.main()
