"""Focused task references, voice followups and confirmed reminder proposals."""
import ast
import datetime as dt
import re
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import unittest


TREE = ast.parse((Path(__file__).resolve().parents[1] / "Nicholas.py").read_text(encoding="utf-8"))
FUNCTIONS = {n.name: n for n in TREE.body if isinstance(n, ast.FunctionDef)}
DIALOG = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreChatDialog")
COMPANION = next(n for n in TREE.body if isinstance(n, ast.ClassDef) and n.name == "NPCoreCompanion")
METHODS = {n.name: n for n in DIALOG.body if isinstance(n, ast.FunctionDef)}


def unpack(node, namespace):
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "<task-followup-test>", "exec"), namespace)
    return namespace[node.name]


class Box:
    class StandardButton:
        Yes = 1
        No = 0
    answer = 0
    prompt = []

    @staticmethod
    def question(*args):
        Box.prompt.append(args)
        return Box.answer


class Dialog:
    def __init__(self):
        self._pc_intent_pending = None
        self._voice_quick_pending = None
        self._voice_auto = False
        self._voice_request = False
        self._voice_action = False
        self._chat_voice_feedback_pending = False
        self._task_focus = None
        self._record_pending = None
        self.history = []
        self.transcript = Mock()
        self.send = Mock()
        self.edit = Mock()
        self.status = Mock()
        self.microphone = Mock()
        self.app = SimpleNamespace(rem=SimpleNamespace(quick=Mock(return_value=True),
                                                         connected=True), state={},
                                   wake=SimpleNamespace(), _voice_feedback=Mock())
        self._resume_voice = Mock()
        self._handle_pc_command = Mock(return_value=False)
        self._is_voice_transcription_artifact = Mock(return_value=False)
        self._send_chat = Mock()

    def isVisible(self):
        return True


class TaskFollowupClientTests(unittest.TestCase):
    def test_voice_followups_skip_generic_voice_intent_classification(self):
        f = unpack(FUNCTIONS["is_npcore_task_followup"], {"re": re})
        focus = {"kind": "tasks", "ids": [2, 3], "selected": 3,
                 "pending_day": "2026-10-29"}
        for text in ("покажи только просроченные",
                     "расскажи подробнее про вторую задачу",
                     "напомни об этом завтра", "в 9 утра"):
            self.assertTrue(f(text, focus), text)
        self.assertFalse(f("в 9 утра", None))
        self.assertFalse(f("привет", focus))
        method = unpack(METHODS["voice_result"],
                        {"is_npcore_task_followup": f, "parse_delete_command": Mock(),
                         "looks_like_windows_intent": lambda _: False})
        dlg = Dialog()
        dlg._task_focus = focus
        method(dlg, {"ok": True, "text": "напомни об этом завтра"}, None)
        dlg._send_chat.assert_called_once_with("напомни об этом завтра")

    def test_context_from_server_is_preserved_but_cleared_on_other_answers(self):
        method = unpack(METHODS["finished_answer"],
                        {"format_nicholas_chat": lambda s: s, "QMessageBox": Box, "russian_question": Box.question,
                         "dt": dt, "time": time})
        dlg = Dialog()
        focus = {"kind": "tasks", "ids": [2, 3], "selected": 3}
        method(dlg, {"content": "Задача №3", "focus": focus}, None)
        self.assertEqual(dlg._task_focus, focus)
        method(dlg, {"content": "Обычный ответ"}, None)
        self.assertIsNone(dlg._task_focus)

    def test_proposal_cancellation_does_not_write_anything(self):
        method = unpack(METHODS["finished_answer"],
                        {"format_nicholas_chat": lambda s: s, "QMessageBox": Box, "russian_question": Box.question,
                         "dt": dt, "time": time})
        dlg = Dialog()
        Box.answer = Box.StandardButton.No
        future = int(time.time()) + 86400
        method(dlg, {"content": "Подтверди",
                     "focus": {"kind": "tasks", "ids": [42], "selected": 42},
                     "reminder_proposal": {"task_id": 42, "text": "Проверить отчёт",
                                           "at_ts": future}}, None)
        dlg.app.rem.quick.assert_not_called()
        self.assertIsNone(dlg._voice_quick_pending)
        self.assertEqual(Box.prompt[-1][-1], Box.StandardButton.No)

    def test_confirmed_proposal_sends_only_exact_validated_timestamp(self):
        method = unpack(METHODS["finished_answer"],
                        {"format_nicholas_chat": lambda s: s, "QMessageBox": Box, "russian_question": Box.question,
                         "dt": dt, "time": time})
        dlg = Dialog()
        Box.answer = Box.StandardButton.Yes
        future = int(time.time()) + 86400
        method(dlg, {"content": "Подтверди",
                     "focus": {"kind": "tasks", "ids": [42], "selected": 42},
                     "reminder_proposal": {"task_id": 42, "text": "Проверить отчёт",
                                           "at_ts": future}}, None)
        label = "Напомнить о задаче №42: Проверить отчёт"
        dlg.app.rem.quick.assert_called_once_with(
            label, "auto", items=[{"type": "reminder", "text": label, "at_ts": future}])
        self.assertEqual(dlg._voice_quick_pending, (label, "auto"))
        dlg.send.setEnabled.assert_called_with(False)

    def test_mismatched_or_stale_proposal_can_never_write(self):
        method = unpack(METHODS["finished_answer"],
                        {"format_nicholas_chat": lambda s: s, "QMessageBox": Box, "russian_question": Box.question,
                         "dt": dt, "time": time})
        Box.answer = Box.StandardButton.Yes
        for proposal in (
            {"task_id": 43, "text": "Wrong", "at_ts": int(time.time()) + 86400},
            {"task_id": 42, "text": "Expired", "at_ts": int(time.time()) - 1000},
            {"task_id": 42, "text": "", "at_ts": int(time.time()) + 86400},
            {"task_id": 42, "text": "Wrong time", "at_ts": "tomorrow"},
        ):
            with self.subTest(proposal=proposal):
                dlg = Dialog()
                method(dlg, {"content": "Подтверди",
                             "focus": {"kind": "tasks", "ids": [42], "selected": 42},
                             "reminder_proposal": proposal}, None)
                dlg.app.rem.quick.assert_not_called()

    def test_unrelated_local_windows_action_clears_task_reference(self):
        source = ast.unparse(METHODS["_handle_pc_command"])
        self.assertIn("self._task_focus = None", source)

    def test_chat_rpc_passes_focus_separately_from_history(self):
        method = unpack(next(x for x in COMPANION.body
                             if isinstance(x, ast.FunctionDef) and x.name == "chat"), {})
        rpc = SimpleNamespace(_run=Mock())
        focus = {"kind": "tasks", "ids": [2, 4], "selected": 4}
        method(rpc, "напомни об этом завтра", [], focus)
        self.assertEqual(rpc._run.call_args.args[3]["focus"], focus)


if __name__ == "__main__":
    unittest.main()
