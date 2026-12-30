"""Natural-language PC commands remain bounded and require explicit approval."""
import ast
import ntpath
from pathlib import Path
import re
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))
FUNCS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
DIALOG = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
COMPANION = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreCompanion")
DIALOG_METHODS = {n.name: n for n in DIALOG.body if isinstance(n, ast.FunctionDef)}


def executable(node, ns):
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "<nicholas-intelligence-test>", "exec"), ns)
    return ns[node.name]


ACTION_REQUEST = executable(FUNCS["looks_like_windows_action_request"], {"re": re})
NORMALIZE_ALLOWED = executable(FUNCS["normalize_allowed_programs"], {"re": re, "ntpath": ntpath})


class Confirm:
    class StandardButton:
        Yes = 1
        No = 0

    selected = 0
    prompts = []

    @staticmethod
    def question(*args):
        Confirm.prompts.append(args)
        return Confirm.selected


class Dialog:
    def __init__(self, text="Николас, я хочу, чтобы комп завершил работу"):
        self._pc_intent_pending = {"text": text, "is_voice": True}
        self._voice_running = False
        self._voice_action = True
        self._voice_auto = False
        self.send = Mock()
        self.status = Mock()
        self.edit = Mock()
        self.microphone = Mock()
        self.transcript = Mock()
        self.history = []
        self._send_chat = Mock()
        self._handle_pc_command = Mock(return_value=True)
        self._resume_voice = Mock()
        self.app = SimpleNamespace(
            rem=SimpleNamespace(connected=True),
            companion=SimpleNamespace(windows_intent=Mock()),
        )

    def isVisible(self):
        return True


class ContextualWindowsTests(unittest.TestCase):
    def test_prefilter_covers_natural_phrases_but_not_general_chat(self):
        cue = executable(FUNCS["looks_like_windows_intent"], {"re": re})
        for text in ("Пожалуйста, пусть компьютер завершит работу",
                     "Сделай системный звук немного тише",
                     "Не мог бы открыть калькулятор?",
                     "Может запустим какое-нибудь приложение?"):
            self.assertTrue(cue(text), text)
        for text in ("Как у меня дела?", "Какие задачи на сегодня?",
                     None, "", "x" * 310):
            self.assertFalse(cue(text), text)

    def test_model_action_is_not_executed_without_confirmation(self):
        function = executable(
            DIALOG_METHODS["_handle_pc_command"],
            {"parse_windows_pc_command": lambda text: None,
             "WINDOWS_PC_TITLES": {"shutdown": "Выключение Windows запрошено",
                                   "calculator": "Открыл калькулятор"},
             "WINDOWS_PC_CONFIRM": {"shutdown": ("Выключение", "Сохрани документы")},
             "QMessageBox": Confirm, "russian_question": Confirm.question,
             "execute_windows_pc_command": Mock(side_effect=AssertionError("No execution")),
             "subprocess": __import__("subprocess")}
        )
        Confirm.selected = Confirm.StandardButton.No
        for action in ("shutdown", "calculator"):
            with self.subTest(action=action):
                d = Dialog()
                self.assertTrue(function(d, "Хочу завершить работу компьютера",
                                         is_voice=True, action_override=action))
                self.assertIn("отменена", str(d.status.setText.call_args))
        self.assertEqual(len(Confirm.prompts), 2)
        self.assertTrue(all(p[-1] == Confirm.StandardButton.Yes for p in Confirm.prompts[-2:]))
        # Explicit No above still cancels model-generated commands.

    def test_only_allowlisted_model_actions_dispatch(self):
        function = executable(
            DIALOG_METHODS["pc_intent_result"],
            {"WINDOWS_PC_TITLES": {"shutdown": "Выключение", "calculator": "Калькулятор"},
             "looks_like_windows_action_request": ACTION_REQUEST})
        approved = Dialog()
        function(approved, {"ok": True, "intent": "windows", "action": "shutdown"}, None)
        approved._handle_pc_command.assert_called_once_with(
            approved._pc_intent_pending["text"] if approved._pc_intent_pending else
            "Николас, я хочу, чтобы комп завершил работу",
            is_voice=True, action_override="shutdown")
        approved._send_chat.assert_not_called()
        self.assertIsNone(approved._pc_intent_pending)
        for bad in (
            {"ok": True, "intent": "windows", "action": ["shutdown"]},
            {"ok": True, "intent": "windows", "action": "delete_files"},
            {"ok": True, "intent": "chat"},
            {"ok": False, "intent": "windows", "action": "shutdown"},
        ):
            with self.subTest(bad=bad):
                dlg = Dialog()
                function(dlg, bad, None)
                dlg._handle_pc_command.assert_not_called()
                dlg._send_chat.assert_called_once()

    def test_old_server_and_network_errors_fallback_to_chat(self):
        method = executable(DIALOG_METHODS["pc_intent_result"],
                            {"WINDOWS_PC_TITLES": {"shutdown": "Выключение"},
                             "looks_like_windows_action_request": ACTION_REQUEST})
        dlg = Dialog()
        method(dlg, None, ("HTTP", "404 Not Found"))
        dlg._send_chat.assert_called_once_with(
            "Николас, я хочу, чтобы комп завершил работу")
        dlg._handle_pc_command.assert_not_called()

    def test_request_passes_only_short_history_and_sets_busy_state(self):
        method = executable(DIALOG_METHODS["_request_pc_intent"], {})
        dlg = Dialog()
        dlg._pc_intent_pending = None
        dlg.history = [{"role": "user", "content": str(i)} for i in range(10)]
        method(dlg, "Запусти программу", is_voice=False)
        self.assertEqual(dlg._pc_intent_pending,
                         {"text": "Запусти программу", "is_voice": False})
        dlg.send.setEnabled.assert_called_once_with(False)
        dlg.app.companion.windows_intent.assert_called_once()
        self.assertEqual(len(dlg.app.companion.windows_intent.call_args.args[1]), 10)

    def test_companion_posts_to_scoped_npcore_endpoint(self):
        method = executable(
            next(n for n in COMPANION.body if isinstance(n, ast.FunctionDef)
                 and n.name == "windows_intent"),
            {"normalize_allowed_programs": NORMALIZE_ALLOWED})
        client = SimpleNamespace(
            _run=Mock(),
            app=SimpleNamespace(state={"allowed_programs": [
                {"name": "Калькулятор", "path": r"C:\Windows\System32\calc.exe"}
            ]}),
        )
        method(client, "Открой калькулятор", [{"role": "user", "content": "text"}])
        self.assertEqual(client._run.call_args.args[:3],
                         ("windows_intent", "POST", "/api/desk/windows/interpret"))
        payload = client._run.call_args.args[3]
        self.assertEqual(payload["text"], "Открой калькулятор")
        self.assertEqual(payload["allowed_programs"], ["Калькулятор"])
        self.assertNotIn("calc.exe", str(payload))

    def test_unknown_action_failure_requires_clarification(self):
        method = executable(
            DIALOG_METHODS["pc_intent_result"],
            {"WINDOWS_PC_TITLES": {"shutdown": "Выключение"},
             "looks_like_windows_action_request": ACTION_REQUEST,
             "unresolved_activation_target": lambda text: "регулятор"})
        dlg = Dialog("Ник, включи регулятор")
        method(dlg, None, ("HTTP", "503 Unavailable"))
        dlg._send_chat.assert_not_called()
        dlg._handle_pc_command.assert_not_called()
        self.assertIn("Ничего не выполнял", str(dlg.transcript.appendPlainText.call_args))


if __name__ == "__main__":
    unittest.main()
