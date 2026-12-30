"""Local Windows commands: allowlist parsing, confirmation, and safe dispatch."""
import ast
import re
from pathlib import Path
import unittest
from unittest.mock import Mock


SOURCE = (Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)
FUNCTIONS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
VALUES = {target.id: n.value for n in TREE.body if isinstance(n, ast.Assign)
          for target in n.targets if isinstance(target, ast.Name)}
DIALOG = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
              and n.name == "NPCoreChatDialog")
APP = next(n for n in TREE.body if isinstance(n, ast.ClassDef)
           and n.name == "NicholasApp")
DIALOG_METHODS = {n.name: n for n in DIALOG.body if isinstance(n, ast.FunctionDef)}
APP_METHODS = {n.name: n for n in APP.body if isinstance(n, ast.FunctionDef)}


def make_scope():
    ns = {"re": re}
    for name in ("WINDOWS_PC_PHRASES", "WINDOWS_PC_CONFIRM", "WINDOWS_PC_TITLES"):
        ns[name] = ast.literal_eval(VALUES[name])
    part = ast.fix_missing_locations(ast.Module(body=[
        FUNCTIONS["parse_windows_pc_command"]], type_ignores=[]))
    exec(compile(part, "<windows-parser>", "exec"), ns)
    return ns


class FakeWidget:
    def __init__(self):
        self.values = []

    def setText(self, value):
        self.values.append(value)

    def appendPlainText(self, value):
        self.values.append(value)

    def clear(self):
        self.values.append("<cleared>")


class FakeDialog:
    def __init__(self):
        self._voice_running = False
        self._voice_action = False
        self._voice_request = False
        self._voice_auto = False
        self.history = []
        self.begin_continuous_session = Mock()
        self.status = FakeWidget()
        self.transcript = FakeWidget()
        self.edit = FakeWidget()
        self.microphone = Mock()
        self.hide = Mock()
        self.resumes = 0
        self._handle_choice_voice_command = Mock(return_value=False)

    def _resume_voice(self):
        self.resumes += 1


class FakeBox:
    class StandardButton:
        Yes = 1
        No = 0

    answer = 0
    calls = []

    @staticmethod
    def question(*args):
        FakeBox.calls.append(args)
        return FakeBox.answer


class WindowsVoiceCommandTests(unittest.TestCase):
    def setUp(self):
        self.ns = make_scope()
        self.parse = self.ns["parse_windows_pc_command"]

    def test_shutdown_with_wake_name_or_as_typed_command(self):
        for text in ("Николас, выключи комп", "НИКОЛАС! Выключи компьютер",
                     "выключи пк", "Выключи ноутбук.", "Николас, выключи комп пожалуйста"):
            self.assertEqual(self.parse(text), "shutdown", text)

    def test_natural_variants_and_polite_wake_phrases(self):
        expected = {
            "Николас, выключи ПК": "shutdown",
            "Николас, пожалуйста, выключи ПК": "shutdown",
            "Эй Николас, выключи пэ ка": "shutdown",
            "Слушай, Николас, выключи мой ноутбук": "shutdown",
            "Николас, ты можешь выключить ПК?": "shutdown",
            "Николас, не мог бы выключить компьютер?": "shutdown",
            "Николас, выруби комп": "shutdown",
            "заверши работу Windows": "shutdown",
            "перезапусти пк": "restart",
            "перезагрузи мой компьютер": "restart",
            "заблокировать экран": "lock",
            "переведи пк в спящий режим": "sleep",
            "сделай звук громче": "volume_up",
            "сделай потише": "volume_down",
            "переключи беззвучный режим": "volume_toggle",
            "покажи калькулятор": "calculator",
            "запусти блокнот": "notepad",
            "открой файловый менеджер": "explorer",
            "покажи диспетчер задач": "taskmgr",
            "сверни окна": "desktop",
            "открой параметры системы": "settings",
        }
        for text, action in expected.items():
            with self.subTest(text=text):
                self.assertEqual(self.parse(text), action)

    def test_variations_never_turn_questions_or_negations_into_commands(self):
        for phrase in (
            "Николас, не выключай ПК",
            "Николас, не выключи компьютер",
            "Николас, пожалуйста, расскажи как выключить ПК",
            "Николас, ты можешь не выключать компьютер?",
            "Николас, выключи ПК и удали файлы",
            "Николас, выключи ПК а потом открой блокнот",
            "Николас, выключи ПК /r",
            "Николас, shutdown.exe /s",
            "Выключи ПК через 20 минут",
            "Прекрати отключать компьютер",
        ):
            with self.subTest(text=phrase):
                self.assertIsNone(self.parse(phrase))

    def test_skroy_and_misheard_sokroy_minimize_one_window(self):
        for text in ("скрой", "Скрой же", "Ник, скрой", "Николас, сокрой",
                     "Николас, сверни", "сверни же"):
            with self.subTest(text=text):
                self.assertEqual(self.parse(text), "window_minimize")
        for text in ("скрой задачу №3", "скрой все записи", "скрой и удали",
                     "не скрой", "как скрыть окно"):
            with self.subTest(text=text):
                self.assertIsNone(self.parse(text))

    def test_other_power_commands_and_windows_actions(self):
        expected = {
            "Николас, перезагрузи компьютер": "restart",
            "заблокируй экран": "lock",
            "переведи компьютер в спящий режим": "sleep",
            "сделай громче": "volume_up",
            "сделай тише": "volume_down",
            "переключи звук": "volume_toggle",
            "открой калькулятор": "calculator",
            "открой блокнот": "notepad",
            "открой проводник": "explorer",
            "открой диспетчер задач": "taskmgr",
            "покажи рабочий стол": "desktop",
            "открой настройки windows": "settings",
        }
        for text, result in expected.items():
            with self.subTest(text=text):
                self.assertEqual(self.parse(text), result)

    def test_no_composites_unrelated_commands_or_shell_injection(self):
        for text in (
            "привет", "Николас, выключи компьютер и удали данные",
            "Николас, открой блокнот и запусти cmd.exe",
            "Николас, выключи комп; del C:\\Windows",
            "расскажи как выключить компьютер", "не выключи компьютер",
            "что делать если компьютер выключился", None, 4,
            "николас выключи компьютер " + "abc" * 100,
        ):
            self.assertIsNone(self.parse(text), text)

    def test_disruptive_actions_are_all_confirmed(self):
        confirmations = self.ns["WINDOWS_PC_CONFIRM"]
        for action in ("shutdown", "restart", "sleep", "lock"):
            self.assertIn(action, confirmations)
        for action in ("calculator", "notepad", "explorer", "volume_up"):
            self.assertNotIn(action, confirmations)

    def _load_dialog_method(self, *, confirm, executor):
        ns = dict(self.ns)
        ns.update({"QMessageBox": FakeBox, "russian_question": FakeBox.question,
                   "execute_windows_pc_command": executor,
                   "parse_nicholas_web_search": lambda text: None,
                   "subprocess": __import__("subprocess")})
        FakeBox.answer = confirm
        FakeBox.calls = []
        method = DIALOG_METHODS["_handle_pc_command"]
        module = ast.fix_missing_locations(ast.Module(body=[ast.FunctionDef(
            name=method.name, args=method.args, body=method.body,
            decorator_list=[], returns=method.returns,
            type_comment=None, **({"type_params": []} if "type_params" in ast.FunctionDef._fields else {})
        )], type_ignores=[]))
        exec(compile(module, "<pc-command-dialog>", "exec"), ns)
        return ns["_handle_pc_command"]

    def test_unconfirmed_shutdown_never_calls_windows(self):
        executor = Mock(side_effect=AssertionError("must not shut down"))
        handler = self._load_dialog_method(confirm=FakeBox.StandardButton.No, executor=executor)
        dlg = FakeDialog()
        self.assertTrue(handler(dlg, "Николас, выключи комп", is_voice=True))
        executor.assert_not_called()
        self.assertFalse(dlg._voice_action)
        self.assertEqual(FakeBox.calls[0][-1], FakeBox.StandardButton.Yes)
        # Default Yes is intentional; explicit No must still cancel safely.
        self.assertIn("отменена", dlg.status.values[-1])
        self.assertEqual(dlg.resumes, 1)

    def test_failed_shutdown_resumes_listening(self):
        executor = Mock(side_effect=OSError("Access denied"))
        handler = self._load_dialog_method(confirm=FakeBox.StandardButton.Yes, executor=executor)
        dlg = FakeDialog()
        self.assertTrue(handler(dlg, "Николас, выключи компьютер", is_voice=True))
        self.assertIn("Ошибка локальной команды", dlg.status.values[-1])
        self.assertEqual(dlg.resumes, 1)
        self.assertFalse(dlg._voice_action)

    def test_confirmed_shutdown_runs_whitelisted_action_only(self):
        executor = Mock(return_value="Выключение Windows запрошено")
        handler = self._load_dialog_method(confirm=FakeBox.StandardButton.Yes, executor=executor)
        dlg = FakeDialog()
        self.assertTrue(handler(dlg, "Николас, выключи комп", is_voice=True))
        executor.assert_called_once_with("shutdown")
        self.assertEqual(dlg.resumes, 0)
        self.assertFalse(dlg._voice_action)

    def test_safe_local_action_does_not_require_confirmation(self):
        executor = Mock(return_value="Открыл блокнот")
        handler = self._load_dialog_method(confirm=FakeBox.StandardButton.No, executor=executor)
        dlg = FakeDialog()
        self.assertTrue(handler(dlg, "открой блокнот"))
        self.assertEqual(FakeBox.calls, [])
        executor.assert_called_once_with("notepad")
        self.assertEqual(dlg.resumes, 1)

    def _load_wake_method(self):
        ns = dict(self.ns)
        ns["time"] = __import__("time")
        ns["allowed_program_for_phrase"] = lambda phrase, entries: None
        ns["allowed_program_focus_for_phrase"] = lambda phrase, entries: None
        ns["requested_named_window_action"] = lambda phrase: None
        ns["execute_named_window_action"] = lambda action, target, entries, on_verified=None: None
        ns["close_visible_window_command"] = lambda phrase, entries, on_verified=None: None
        ns["focus_visible_window_command"] = lambda phrase, entries: None
        for name in ("remaining_nicholas_command", "nicholas_voice_session_goodbye"):
            node = FUNCTIONS[name]
            exec(compile(ast.fix_missing_locations(ast.Module(
                body=[node], type_ignores=[])), "<wake-command>", "exec"), ns)
        wake = APP_METHODS["_on_wake_detected"]
        exec(compile(ast.fix_missing_locations(ast.Module(
            body=[wake], type_ignores=[])), "<wake-command>", "exec"), ns)
        return ns["_on_wake_detected"]

    def test_wake_detected_executes_local_command_even_without_npcore_or_wav(self):
        from types import SimpleNamespace
        executor = Mock(side_effect=AssertionError("must not shut down without confirmation"))
        handle = self._load_dialog_method(confirm=FakeBox.StandardButton.No, executor=executor)
        dialog = FakeDialog()
        dialog._handle_pc_command = lambda text, is_voice=False: handle(
            dialog, text, is_voice=is_voice)
        wake = Mock()
        companion = Mock()
        app = SimpleNamespace(
            _quitting=False, state={"wake_by_name": True}, wake=wake,
            rem=SimpleNamespace(connected=False), _npcore_chat=dialog,
            open_npcore_chat=Mock(), companion=companion, _voice_feedback=Mock(),
        )
        self._load_wake_method()(app, b"", "Николас, выключи ПК")
        app.open_npcore_chat.assert_called_once_with()
        wake.pause.assert_called_once_with()
        wake._reset_failures.assert_called_once_with()
        self.assertEqual(len(FakeBox.calls), 1)
        self.assertIn("отменена", dialog.status.values[-1])
        executor.assert_not_called()
        companion.voice.assert_not_called()

    def test_unrelated_wake_phrase_still_uses_server_with_valid_wav(self):
        from types import SimpleNamespace
        dialog = FakeDialog()
        dialog._handle_pc_command = Mock(return_value=False)
        companion = Mock()
        app = SimpleNamespace(
            _quitting=False, state={"wake_by_name": True}, wake=Mock(),
            rem=SimpleNamespace(connected=True), _npcore_chat=dialog,
            open_npcore_chat=Mock(), companion=companion, _voice_feedback=Mock(),
        )
        self._load_wake_method()(app, b"audio-after-name", "Николас, какие планы на сегодня")
        dialog._handle_pc_command.assert_called_once_with(
            "какие планы на сегодня", is_voice=True)
        self.assertTrue(dialog._voice_request)
        companion.voice.assert_called_once_with(b"audio-after-name")

    def test_wake_nonlocal_phrase_never_uploads_untrimmed_audio(self):
        from types import SimpleNamespace
        dialog = FakeDialog()
        dialog._handle_pc_command = Mock(return_value=False)
        companion = Mock()
        app = SimpleNamespace(
            _quitting=False, state={"wake_by_name": True}, wake=Mock(),
            rem=SimpleNamespace(connected=True), _npcore_chat=dialog,
            open_npcore_chat=Mock(), companion=companion, _voice_feedback=Mock(),
        )
        self._load_wake_method()(app, b"", "Николас, какие планы на сегодня")
        companion.voice.assert_not_called()
        self.assertFalse(dialog._voice_request)

    def test_local_actions_are_handled_before_npcore_chat_or_voice_intents(self):
        voice = ast.unparse(DIALOG_METHODS["voice_result"])
        submit = ast.unparse(DIALOG_METHODS["submit"])
        self.assertLess(voice.index("self._handle_pc_command(text, is_voice=True)"),
                        voice.index("action = data.get('action')"))
        self.assertLess(submit.index("self._handle_pc_command(text, is_voice=False)"),
                        submit.index("if not self.app.rem.connected:"))
        self.assertIn("self._handle_pc_command", voice)
        self.assertIn("self._handle_pc_command", submit)

    def test_fixed_native_commands_not_shell_and_no_forced_shutdown(self):
        code = ast.unparse(FUNCTIONS["execute_windows_pc_command"])
        self.assertIn("'shutdown.exe'", code)
        self.assertIn("shell=False", code)
        self.assertIn("'/t', '0'", code)
        self.assertNotIn("'/f'", code)
        self.assertIn("LockWorkStation", code)
        self.assertIn("SetSuspendState", code)
        self.assertIn("keybd_event", code)
        self.assertNotIn("os.system", code)
        self.assertNotIn("shell=True", code)

    def test_menu_help_is_reachable_and_existing_commands_survive(self):
        menu = ast.unparse(APP_METHODS["build_menu"])
        self.assertIn("Управление Windows", menu)
        self.assertIn("self.show_windows_commands", menu)
        self.assertIn("Действия", menu)
        self.assertIn("NPCore", menu)
        self.assertIn("Обновить с GitHub", menu)


if __name__ == "__main__":
    unittest.main()
