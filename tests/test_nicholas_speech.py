"""Opt-in offline text-to-speech cannot record its own playback or run without permission."""
import ast
from pathlib import Path
import re
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import Mock, patch


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
CLASS = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasSpeech")
CHAT = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")


class FakeQObject:
    def __init__(self, parent=None):
        self.parent = parent


class FakeSignal:
    def __init__(self):
        self.callback = None

    def connect(self, callback):
        self.callback = callback

    def emit(self, value):
        if self.callback:
            self.callback(value)


class FakeLocale:
    class Language:
        Russian = 1
        English = 2

    def __init__(self, language):
        self._language = language

    def language(self):
        return self._language


class FakeEngine:
    class State:
        Ready = "ready"
        Error = "error"

    allowed_engines = ["windows"]
    locales = [FakeLocale(FakeLocale.Language.Russian)]
    instances = []

    @classmethod
    def availableEngines(cls):
        return cls.allowed_engines

    def __init__(self, parent):
        self.parent = parent
        self.stateChanged = FakeSignal()
        self.words = []
        self.stopped = 0
        self.speed = None
        self.volume = None
        self.locale = None
        self.instances.append(self)

    def state(self):
        return self.State.Ready

    def availableLocales(self):
        return self.locales

    def setLocale(self, locale):
        self.locale = locale

    def setRate(self, value):
        self.speed = value

    def setVolume(self, value):
        self.volume = value

    def say(self, text):
        self.words.append(text)

    def stop(self):
        self.stopped += 1
        self.stateChanged.emit(self.State.Ready)

    def deleteLater(self):
        pass


class SpeechTests(unittest.TestCase):
    def setUp(self):
        FakeEngine.instances.clear()
        FakeEngine.locales = [FakeLocale(FakeLocale.Language.Russian)]
        FakeEngine.allowed_engines = ["windows"]
        module = ModuleType("PySide6.QtTextToSpeech")
        module.QTextToSpeech = FakeEngine
        self.mock_pyside = ModuleType("PySide6")
        self.patch = patch.dict(sys.modules, {
            "PySide6": self.mock_pyside,
            "PySide6.QtTextToSpeech": module,
        })
        self.patch.start()
        self.addCleanup(self.patch.stop)
        ns = {"QObject": FakeQObject, "QLocale": FakeLocale, "IS_WIN": True,
              "re": re, "log": Mock()}
        exec(compile(ast.fix_missing_locations(ast.Module(
            body=[CLASS], type_ignores=[])), "<nicholas-speech>", "exec"), ns)
        self.speech_cls = ns["NicholasSpeech"]
        state = {"tts_on": False, "tts_rate": 0.0, "tts_volume": 0.8}
        self.app = SimpleNamespace(state=state, _quitting=False, wake=Mock())
        self.app._set = lambda key, value: state.__setitem__(key, value)
        self.app.wake.paused = False

    def test_disabled_by_default_and_no_engine_or_side_effects(self):
        voice = self.speech_cls(self.app)
        self.assertFalse(voice.speak("Это текст"))
        self.assertFalse(FakeEngine.instances)
        self.assertFalse(self.app.state["tts_on"])

    def test_explicit_enable_uses_russian_locale_and_settings(self):
        voice = self.speech_cls(self.app)
        self.assertTrue(voice.enable(True))
        self.assertTrue(self.app.state["tts_on"])
        self.assertEqual(FakeEngine.instances[0].locale.language(),
                         FakeLocale.Language.Russian)
        self.assertEqual(FakeEngine.instances[0].volume, 0.8)
        voice.set_rate(0.25)
        voice.set_volume(0.35)
        self.assertEqual(self.app.state["tts_rate"], 0.25)
        self.assertEqual(self.app.state["tts_volume"], 0.35)
        self.assertEqual((voice.engine.speed, voice.engine.volume), (0.25, 0.35))

    def test_no_engine_or_russian_voice_remains_disabled(self):
        FakeEngine.allowed_engines = []
        voice = self.speech_cls(self.app)
        self.assertFalse(voice.enable(True))
        self.assertFalse(self.app.state["tts_on"])
        self.assertIn("нет доступного движка", voice.problem)
        FakeEngine.allowed_engines = ["windows"]
        FakeEngine.locales = [FakeLocale(FakeLocale.Language.English)]
        self.assertFalse(voice.enable(True))
        self.assertIn("русский голос", voice.problem)
        self.assertFalse(self.app.state["tts_on"])

    def test_speech_stops_microphone_and_resumes_after_output(self):
        voice = self.speech_cls(self.app)
        voice.enable(True)
        mic = SimpleNamespace(stop=Mock())
        chat = SimpleNamespace(microphone=mic, _voice_running=True,
                               _resume_voice=Mock(), isVisible=lambda: True)
        self.assertTrue(voice.speak("**Привет**. У тебя 2 задачи.", chat=chat))
        self.assertTrue(voice.active)
        self.assertFalse(chat._voice_running)
        mic.stop.assert_called_once_with(cancel=True)
        self.assertEqual(voice.engine.words, [" Привет . У тебя 2 задачи."])
        chat._resume_voice.assert_not_called()
        voice._state_changed(FakeEngine.State.Ready)
        self.assertFalse(voice.active)
        chat._resume_voice.assert_called_once()
        self.app.wake.pause.assert_not_called()

    def test_stop_interrupts_and_disabled_audio_does_not_resume_recognition_twice(self):
        voice = self.speech_cls(self.app)
        voice.enable(True)
        chat = SimpleNamespace(_voice_running=False, _resume_voice=Mock(),
                               isVisible=lambda: True)
        self.assertTrue(voice.speak("Тест", chat=chat))
        voice.stop()
        voice.stop()
        self.assertFalse(voice.active)
        self.assertEqual(voice.engine.stopped, 1)
        chat._resume_voice.assert_called_once()
        voice.enable(False)
        self.assertFalse(voice.speak("Больше не говори"))
        self.assertFalse(self.app.state["tts_on"])

    def test_chat_and_settings_uses_speech_without_forcing_tts(self):
        chat_source = ast.unparse(CHAT)
        app_source = ast.unparse(APP)
        self.assertIn("talker.speak(answer, chat=self)", chat_source)
        self.assertIn("getattr(talker, 'active', False)", chat_source)
        self.assertIn("self.app.speech.stop()", chat_source)
        self.assertIn("Голосовые ответы", app_source)
        self.assertIn("Озвучивать ответы NPCore", app_source)
        self.assertIn("self.speech = NicholasSpeech(self)", app_source)
        defaults = next(n for n in TREE.body if isinstance(n, ast.Assign)
                        and any(isinstance(target, ast.Name) and target.id == "DEFAULT_STATE"
                                for target in n.targets))
        settings = ast.literal_eval(defaults.value)
        self.assertIs(settings["tts_on"], False)


if __name__ == "__main__":
    unittest.main()
