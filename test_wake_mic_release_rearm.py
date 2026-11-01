import ast
import time
import types
import unittest
from pathlib import Path
from unittest.mock import Mock


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
TREE = ast.parse(SOURCE)
WAKE = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
            and node.name == "NicholasWakeListener")
METHOD = next(node for node in WAKE.body if isinstance(node, ast.FunctionDef)
              and node.name == "refresh")


class WakeMicReleaseTests(unittest.TestCase):
    def setUp(self):
        self.mic_worker = types.SimpleNamespace(is_alive=Mock(return_value=True))
        self.chat = types.SimpleNamespace(
            isVisible=lambda: True, _voice_auto=False, _voice_running=False,
            microphone=types.SimpleNamespace(worker=self.mic_worker),
        )
        self.scheduled = []
        self.threads = []
        self.assets = Mock(return_value=True)

        class FakeThread:
            def __init__(_thread, **kwargs):
                self.threads.append(_thread)
                _thread.kwargs = kwargs
                _thread.started = False

            def start(_thread):
                _thread.started = True

        ns = {
            "QTimer": types.SimpleNamespace(
                singleShot=lambda delay, fn: self.scheduled.append((delay, fn))),
            "time": time,
            "wake_assets_present": self.assets,
            "threading": types.SimpleNamespace(Thread=FakeThread, Event=lambda: object()),
        }
        exec(compile(ast.fix_missing_locations(ast.Module(body=[METHOD], type_ignores=[])),
                     "Nicholas.py", "exec"), ns)
        self.method = ns["refresh"]
        self.wake = types.SimpleNamespace(
            app=types.SimpleNamespace(_npcore_chat=self.chat, _quitting=False,
                                      state={"wake_by_name": True}),
            paused=False, failed=False, installing=False, _retry_at=0.0,
            worker=None, stop=Mock(), set_status=Mock(),
            _listen=Mock(), refresh=None,
        )
        self.wake.refresh = lambda: self.method(self.wake)

    def test_resume_after_dialog_close_schedules_prompt_refresh(self):
        wake_class = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
                          and node.name == "NicholasWakeListener")
        resume_method = next(node for node in wake_class.body
                             if isinstance(node, ast.FunctionDef) and node.name == "resume")
        scheduled = []
        ns = {"QTimer": types.SimpleNamespace(
            singleShot=lambda delay, fn: scheduled.append((delay, fn)))}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[resume_method], type_ignores=[])),
                     "Nicholas.py", "exec"), ns)
        self.wake.paused = True
        self.wake.refresh = Mock()
        ns["resume"](self.wake)
        self.assertFalse(self.wake.paused)
        self.assertEqual([delay for delay, _ in scheduled], [50])
        scheduled[0][1]()
        self.wake.refresh.assert_called_once_with()

    def test_active_dialog_microphone_defers_wake_capture(self):
        self.wake.refresh()
        self.assertFalse(self.threads)
        self.wake.stop.assert_called_once_with()
        self.wake.set_status.assert_called_with("Ожидаю освобождения микрофона")
        self.assertEqual([delay for delay, _ in self.scheduled], [100])
        self.assets.assert_not_called()

    def test_listener_rearms_after_microphone_worker_exits(self):
        self.wake.refresh()
        self.mic_worker.is_alive.return_value = False
        self.scheduled.pop()[1]()
        self.assertEqual(len(self.threads), 1)
        self.assertTrue(self.threads[0].started)
        self.wake.set_status.assert_called_with("Ожидаю обращения «Николас» или «Ник»")

    def test_no_rearm_while_wake_paused(self):
        self.wake.paused = True
        self.wake.refresh()
        self.assertEqual(self.scheduled, [])
        self.assertEqual(self.threads, [])
        self.wake.stop.assert_called_once_with()

    def test_no_competing_listeners_while_previous_worker_alive(self):
        self.mic_worker.is_alive.return_value = False
        previous = types.SimpleNamespace(is_alive=lambda: True)
        self.wake.worker = previous
        self.wake.refresh()
        self.assertEqual(len(self.threads), 0)
        self.assertEqual([delay for delay, _ in self.scheduled], [100])


if __name__ == "__main__":
    unittest.main()
