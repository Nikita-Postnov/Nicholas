"""Регрессия: локальное голосовое обращение включено по умолчанию, но отключаемо."""
import ast
from pathlib import Path
import tempfile
import unittest


SRC = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SRC)


def node(name):
    return next(n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == name)


def app_method(name):
    app = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasApp")
    return next(n for n in app.body if isinstance(n, ast.FunctionDef) and n.name == name)


def wake_method(name):
    listener = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NicholasWakeListener")
    return next(n for n in listener.body if isinstance(n, ast.FunctionDef) and n.name == name)


SCOPE = {"re": __import__("re")}
exec(compile(ast.Module(body=[node("contains_nicholas_wake"),
                              node("remaining_nicholas_command")], type_ignores=[]),
             "<wake-name>", "exec"), SCOPE)


class WakeNameTests(unittest.TestCase):
    def test_default_is_enabled_and_persistently_overridable(self):
        default = next(n for n in TREE.body if isinstance(n, ast.Assign) and
                       any(isinstance(t, ast.Name) and t.id == "DEFAULT_STATE" for t in n.targets))
        state = ast.literal_eval(default.value)
        self.assertIs(state["wake_by_name"], True)
        menu = ast.unparse(app_method("build_menu"))
        self.assertIn("Активация по имени", menu)
        self.assertIn("wake_action.setCheckable(True)", menu)
        self.assertIn("wake_action.setChecked(bool(st.get('wake_by_name', True)))", menu)
        self.assertIn("wake_action.toggled.connect(self._toggle_wake)", menu)
        code = ast.unparse(app_method("_toggle_wake"))
        self.assertIn("self.state['wake_by_name'] = bool(enabled)", code)
        self.assertIn("save_state(self.state)", code)
        self.assertIn("self.wake.pause()", code)

    def test_name_recognition_matches_whole_russian_word(self):
        detect = SCOPE["contains_nicholas_wake"]
        for text in ("Николас", "Николас, какие задачи?", "Эй, Николас!", "НИКОЛАС"):
            self.assertTrue(detect(text), text)
        for text in ("", "Ника", "Николасов", "псевдониколас", "Про проект поговорим"):
            self.assertFalse(detect(text), text)

    def test_name_is_removed_before_followup_command(self):
        strip = SCOPE["remaining_nicholas_command"]
        self.assertEqual(strip("Николас, какие у меня задачи?"), "какие у меня задачи?")
        self.assertEqual(strip("Николас!"), "")
        self.assertEqual(strip("Какие задачи?"), "")

    def test_background_audio_is_local_until_wake(self):
        source = ast.unparse(wake_method("_listen"))
        self.assertIn("from vosk import KaldiRecognizer, Model, SetLogLevel", source)
        self.assertIn("on_chunk=process_audio_chunk", source)
        self.assertIn("nicholas_wake_stream_result(recognizer, pcm)", source)
        self.assertIn("verified_nicholas_wake(phrase, words, min_confidence=final_minimum)", source)
        self.assertIn("self.detected.emit(command_audio, phrase)", source)
        self.assertNotIn("companion.voice", source)
        self.assertNotIn("http_json", source)
        wake = ast.unparse(app_method("_on_wake_detected"))
        self.assertIn("self.open_npcore_chat()", wake)
        self.assertIn("self.companion.voice(wav)", wake)

    def test_chat_suspends_wake_to_avoid_microphone_conflict(self):
        dialog = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
        methods = {n.name: ast.unparse(n) for n in dialog.body if isinstance(n, ast.FunctionDef)}
        self.assertNotIn("self.app.wake.pause()", methods["showEvent"])
        self.assertIn("self.app.wake.pause()", methods["_start_voice"])
        self.assertIn("self.app.wake.resume()", methods["hideEvent"])
        self.assertNotIn("self.app.wake.resume()", methods["closeEvent"])
        self.assertIn("self.wake.pause()", ast.unparse(app_method("quit")))

    def test_installer_is_nonadmin_and_uses_official_model(self):
        installer = ast.unparse(node("install_nicholas_wake_assets"))
        self.assertIn("vosk==0.3.45", installer)
        self.assertIn("--target", installer)
        self.assertIn("download_nicholas_wake_model(archive)", installer)
        self.assertIn("NICHOLAS_VOSK_MIRRORS", SRC)
        self.assertIn("zipfile.ZipFile", installer)
        self.assertIn("350 * 1024 * 1024", installer)
        self.assertIn("os.replace(stage, root)", installer)
        self.assertIn("alphacephei.com/vosk/models/vosk-model-small-ru-0.22.zip", SRC)


if __name__ == "__main__":
    unittest.main()
