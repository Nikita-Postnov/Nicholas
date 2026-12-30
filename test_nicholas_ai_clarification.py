import ast
import re
import types
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8")
TREE = ast.parse(SOURCE)


def extract(name, owner=None, bindings=None):
    owner_nodes = TREE.body
    if owner:
        owner_nodes = next(
            node.body for node in TREE.body
            if isinstance(node, ast.ClassDef) and node.name == owner
        )
    fn = next(
        node for node in owner_nodes
        if isinstance(node, ast.FunctionDef) and node.name == name
    )
    context = dict(bindings or {})
    exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])),
                 "Nicholas.py", "exec"), context)
    return context[name]


class DummyControl:
    def __init__(self):
        self.text = ""
        self.lines = []
        self.enabled = False

    def setText(self, value):
        self.text = value

    def setPlainText(self, value):
        self.text = value

    def appendPlainText(self, value):
        self.lines.append(value)

    def setEnabled(self, value):
        self.enabled = value


class DummyDialog:
    def __init__(self):
        self._voice_auto = True
        self._voice_request = True
        self._voice_action = True
        self._pc_intent_pending = {"text": "Сделай что-нибудь с окном", "is_voice": True}
        self._task_focus = None
        self.status = DummyControl()
        self.transcript = DummyControl()
        self.edit = DummyControl()
        self.send = DummyControl()
        self.app = types.SimpleNamespace(rem=types.SimpleNamespace(connected=True),
                                         state={}, wake=types.SimpleNamespace(),
                                         _voice_feedback=lambda *args, **kwargs: None)
        self.executions = []
        self.chats = []

    def isVisible(self):
        return True

    def _is_voice_transcription_artifact(self, text):
        return False

    def _handle_pc_command(self, *args, **kwargs):
        self.executions.append((args, kwargs))
        return False

    def _send_chat(self, text):
        self.chats.append(text)

    def submit(self):
        self.chats.append("submit")


class NicholasClarificationTests(unittest.TestCase):
    def test_wake_direct_phrases_stay_local(self):
        parser = extract("looks_like_windows_intent", bindings={"re": re})
        self.assertTrue(parser("Николас, переключи на следующую песню"))
        self.assertTrue(parser("Выведи окно браузера на передний план"))
        self.assertFalse(parser("Как дела?"))

    def test_ambiguous_npcore_voice_does_not_execute(self):
        dialog = DummyDialog()
        handler = extract("voice_result", "NPCoreChatDialog", {
            "parse_delete_command": lambda text: None,
            "is_npcore_task_followup": lambda text, focus: False,
            "looks_like_windows_intent": lambda text: False,
        })
        dialog._handle_pc_command = lambda *args, **kwargs: False
        handler(dialog, {
            "ok": True, "text": "Запиши про завтра",
            "action": {
                "intent": "clarify",
                "question": "Это задача или напоминание?",
            },
        }, None)
        self.assertEqual(dialog.executions, [])
        self.assertEqual(dialog.chats, [])
        self.assertFalse(dialog._voice_auto)
        self.assertTrue(dialog.send.enabled)
        self.assertIn("задача или напоминание", dialog.status.text)
        self.assertIn("Запиши про завтра", dialog.edit.text)

    def test_ambiguous_windows_intent_does_not_execute_or_fall_back_to_chat(self):
        dialog = DummyDialog()
        handler = extract("pc_intent_result", "NPCoreChatDialog")
        handler(dialog, {
            "ok": True, "intent": "clarify",
            "question": "Свернуть окно или закрыть?",
        }, None)
        self.assertEqual(dialog.executions, [])
        self.assertEqual(dialog.chats, [])
        self.assertFalse(dialog._voice_auto)
        self.assertTrue(dialog.send.enabled)
        self.assertIn("Свернуть окно или закрыть?", dialog.status.text)

    def test_valid_windows_action_keeps_confirmed_action_path(self):
        dialog = DummyDialog()
        dialog._handle_pc_command = lambda *args, **kwargs: dialog.executions.append((args, kwargs)) or True
        handler = extract("pc_intent_result", "NPCoreChatDialog", {
            "WINDOWS_PC_TITLES": {"calculator": "Открыл калькулятор"},
        })
        handler(dialog, {"ok": True, "intent": "windows", "action": "calculator"}, None)
        self.assertEqual(dialog.executions[0][1]["action_override"], "calculator")
        self.assertEqual(dialog.chats, [])


if __name__ == "__main__":
    unittest.main()
