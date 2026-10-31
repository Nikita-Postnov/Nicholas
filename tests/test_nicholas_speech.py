"""Isolated opt-in Windows speech must not crash Nicholas or record its own playback."""
import ast
import base64
from pathlib import Path
import re
import shutil
import subprocess
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
CLASS = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasSpeech")
CHAT = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")

class FakeQObject:
    def __init__(self, parent=None):
        self.parent = parent

class FakeProcess:
    def __init__(self):
        self.returncode = None
        self.terminated = 0
    def poll(self):
        return self.returncode
    def terminate(self):
        self.terminated += 1
        self.returncode = -15

class SpeechTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.processes = []
        def launch(argv, **kwargs):
            self.calls.append((argv, kwargs))
            process = FakeProcess()
            self.processes.append(process)
            return process
        self.which = lambda name: "C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe"
        timer = SimpleNamespace(singleShot=Mock())
        self.timer = timer
        ns = {"QObject": FakeQObject, "IS_WIN": True, "nicholas_piper_assets": lambda: None, "shutil": SimpleNamespace(which=lambda name: self.which(name)),
              "re": re, "base64": base64, "time": time, "subprocess": SimpleNamespace(
                  Popen=launch, DEVNULL=subprocess.DEVNULL),
              "CREATE_NO_WINDOW": 0x08000000, "QTimer": timer, "log": Mock()}
        exec(compile(ast.Module(body=[CLASS], type_ignores=[]), "<isolated-speech>", "exec"), ns)
        self.speech_cls = ns["NicholasSpeech"]
        state = {"tts_on": False, "tts_rate": 0.0, "tts_volume": 0.8}
        self.app = SimpleNamespace(state=state, _quitting=False, wake=Mock())
        self.app._set = lambda key, value: state.__setitem__(key, value)
        self.app.wake.paused = False

    def test_disabled_by_default(self):
        voice = self.speech_cls(self.app)
        self.assertFalse(voice.speak("Привет"))
        self.assertEqual(self.calls, [])

    def test_enable_requires_windows_powershell(self):
        voice = self.speech_cls(self.app)
        self.which = lambda name: None
        self.assertFalse(voice.enable(True))
        self.assertFalse(self.app.state["tts_on"])
        self.assertIn("PowerShell", voice.problem)
        self.which = lambda name: "powershell.exe"
        self.assertTrue(voice.enable(True))
        voice.set_rate(0.25)
        voice.set_volume(0.35)
        self.assertEqual(self.app.state["tts_rate"], 0.25)
        self.assertEqual(self.app.state["tts_volume"], 0.35)
        self.assertEqual(self.calls, [])

    def test_speech_runs_in_subprocess_and_resumes_chat(self):
        voice = self.speech_cls(self.app)
        voice.enable(True)
        mic = SimpleNamespace(stop=Mock())
        chat = SimpleNamespace(microphone=mic, _voice_running=True,
                               _resume_voice=Mock(), isVisible=lambda: True)
        self.assertTrue(voice.speak("**Привет**. У тебя 2 задачи.", chat=chat))
        mic.stop.assert_called_once_with(cancel=True)
        self.assertFalse(chat._voice_running)
        argv, kwargs = self.calls[-1]
        self.assertEqual(argv[0], "powershell.exe")
        self.assertIn("-EncodedCommand", argv)
        self.assertFalse(kwargs["shell"])
        self.assertEqual(kwargs["creationflags"], 0x08000000)
        script = base64.b64decode(argv[-1]).decode("utf-16-le")
        self.assertIn("FromBase64String", script)
        self.assertNotIn("Привет", script)
        self.processes[-1].returncode = 0
        voice._check_process()
        self.assertFalse(voice.active)
        chat._resume_voice.assert_called_once()
        self.assertGreater(chat._tts_resume_after, time.monotonic())

    def test_stop_and_background_wake_recovery(self):
        voice = self.speech_cls(self.app)
        voice.enable(True)
        self.assertTrue(voice.speak("Тест"))
        self.app.wake.pause.assert_called_once()
        voice.stop()
        voice.stop()
        self.assertEqual(self.processes[-1].terminated, 1)
        self.app.wake.resume.assert_called_once()
        self.assertFalse(voice.active)
        voice.enable(False)
        self.assertFalse(voice.speak("Не озвучивать"))

    def test_chat_integration_and_opt_in_default(self):
        chat_source = ast.unparse(CHAT)
        app_source = ast.unparse(APP)
        self.assertIn("talker.speak(answer, chat=self)", chat_source)
        self.assertIn("self.app.speech.stop()", chat_source)
        self.assertIn("Озвучивать ответы NPCore", app_source)
        defaults = next(n for n in TREE.body if isinstance(n, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == "DEFAULT_STATE"
                                for target in n.targets))
        self.assertFalse(ast.literal_eval(defaults.value)["tts_on"])

if __name__ == "__main__":
    unittest.main()
