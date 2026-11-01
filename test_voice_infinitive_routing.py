import ast
import re
import types
import unittest
from pathlib import Path


SOURCE = Path(__file__).with_name("Nicholas.py").read_text(encoding="utf-8-sig")
TREE = ast.parse(SOURCE)


def function_node(name, owner=None):
    nodes = TREE.body
    if owner:
        nodes = next(node.body for node in TREE.body
                     if isinstance(node, ast.ClassDef) and node.name == owner)
    return next(node for node in nodes
                if isinstance(node, ast.FunctionDef) and node.name == name)


ns = {"re": re}
for name in ("requested_program_target", "unresolved_activation_target", "looks_like_windows_action_request"):
    node = function_node(name)
    exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                 "Nicholas.py", "exec"), ns)


class VoiceInfinitiveRoutingTests(unittest.TestCase):
    def test_imperative_and_infinitive_share_activation_target(self):
        target = ns["unresolved_activation_target"]
        for text in (
            "включи регулятор",
            "включить регулятор",
            "Николас, включить регулятор",
            "Николас, включи регулятор",
        ):
            with self.subTest(text=text):
                self.assertEqual(target(text), "регулятор")

    def test_questions_and_negations_are_not_commands(self):
        target = ns["unresolved_activation_target"]
        for text in ("как включить регулятор", "не включай регулятор",
                     "регулятор включить?", "открой калькулятор",
                     "сегодня я хочу включить регулятор", ""):
            with self.subTest(text=text):
                self.assertIsNone(target(text))

    def test_unresolved_activation_is_clarified_before_chat_fallback(self):
        src = ast.unparse(function_node("_handle_pc_command", "NPCoreChatDialog"))
        self.assertIn("unresolved_activation_target(text)", src)
        self.assertIn("Никакое действие пока не выполнено.", src)
        self.assertLess(src.index("run_allowed_program_command"),
                        src.index("unresolved_activation_target(text)"))
        self.assertLess(src.index("unresolved_activation_target(text)"),
                        src.index("return False"))

    def test_voice_uses_local_command_handler_before_remote_intent(self):
        src = ast.unparse(function_node("voice_result", "NPCoreChatDialog"))
        self.assertLess(src.index("self._handle_pc_command(text, is_voice=True)"),
                        src.index("looks_like_windows_intent(text)"))

    def test_unrecognized_infinite_form_is_handled_locally_without_execution(self):
        commands = []
        status_messages = []
        transcripts = []
        clears = []
        resumes = []
        dialog = types.SimpleNamespace(
            app=types.SimpleNamespace(
                state={"allowed_programs": [], "voice_aliases": {}},
                run_allowed_program_command=lambda *a, **k: commands.append("program") or None,
            ),
            status=types.SimpleNamespace(setText=status_messages.append),
            transcript=types.SimpleNamespace(appendPlainText=transcripts.append),
            edit=types.SimpleNamespace(clear=lambda: clears.append(True)),
            _resume_voice=lambda: resumes.append(True),
        )
        bindings = dict(ns,
            parse_windows_pc_command=lambda *a, **k: None,
            WINDOWS_PC_TITLES={},
            requested_named_window_action=lambda text: None,
            close_visible_window_command=lambda *a, **k: None,
            focus_visible_window_command=lambda *a, **k: None,
            parse_browser_open_intent=lambda text: False,
            program_phrase_needs_configuration=lambda *a, **k: False,
        )
        node = function_node("_handle_pc_command", "NPCoreChatDialog")
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                     "Nicholas.py", "exec"), bindings)
        handled = bindings["_handle_pc_command"](dialog, "включить регулятор", is_voice=True)
        self.assertTrue(handled)
        self.assertIn("регулятор", status_messages[-1])
        self.assertIn("Никакое действие пока не выполнено", transcripts[-1])
        self.assertEqual(commands, ["program"])
        self.assertEqual(clears, [True])
        self.assertEqual(resumes, [True])

    def test_multiple_action_verbs_use_semantic_intent(self):
        parser = ns["looks_like_windows_action_request"]
        for phrase in (
            "Николас, включи регулятор",
            "Ник, включи регулятор",
            "включить регулятор",
            "сделай подсветку ярче",
            "уменьши яркость экрана",
            "пожалуйста, открой мои настройки",
            "свернуть текущее окно",
            "переключи на другую программу",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(parser(phrase))
        for phrase in (
            "как включить регулятор?",
            "не включай регулятор",
            "если надо включить регулятор",
            "сегодня я включил подсветку",
            "включи свет и потом выключи компьютер",
            "привет",
        ):
            with self.subTest(phrase=phrase):
                self.assertFalse(parser(phrase))

    def test_connected_unknown_activation_asks_semantic_classifier(self):
        requests = []
        dialog = types.SimpleNamespace(
            app=types.SimpleNamespace(
                rem=types.SimpleNamespace(connected=True),
                state={"allowed_programs": [], "voice_aliases": {}},
                run_allowed_program_command=lambda *a, **k: None,
            ),
            _request_pc_intent=lambda text, **opts: requests.append((text, opts)),
        )
        bindings = dict(ns,
            parse_windows_pc_command=lambda *a, **k: None,
            WINDOWS_PC_TITLES={},
            requested_named_window_action=lambda text: None,
            close_visible_window_command=lambda *a, **k: None,
            focus_visible_window_command=lambda *a, **k: None,
            parse_browser_open_intent=lambda text: False,
            program_phrase_needs_configuration=lambda *a, **k: False,
        )
        node = function_node("_handle_pc_command", "NPCoreChatDialog")
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                     "Nicholas.py", "exec"), bindings)
        self.assertTrue(bindings["_handle_pc_command"](dialog, "включить регулятор", is_voice=True))
        self.assertEqual(requests, [("включить регулятор", {"is_voice": True})])

    def test_ai_chat_fallback_for_action_asks_clarification_instead(self):
        transcripts, chats, statuses, resumed = [], [], [], []
        dialog = types.SimpleNamespace(
            _pc_intent_pending={"text": "сделай подсветку ярче", "is_voice": True},
            _voice_action=True,
            _voice_auto=True,
            _task_focus=None,
            send=types.SimpleNamespace(setEnabled=lambda *_: None),
            isVisible=lambda: True,
            status=types.SimpleNamespace(setText=statuses.append),
            transcript=types.SimpleNamespace(appendPlainText=transcripts.append),
            _send_chat=chats.append,
            _resume_voice=lambda: resumed.append(True),
        )
        node = function_node("pc_intent_result", "NPCoreChatDialog")
        bindings = dict(ns)
        exec(compile(ast.fix_missing_locations(ast.Module(body=[node], type_ignores=[])),
                     "Nicholas.py", "exec"), bindings)
        bindings["pc_intent_result"](dialog, {"ok": True, "intent": "chat"}, None)
        self.assertEqual(chats, [])
        self.assertIn("Ничего не выполнял", transcripts[-1])
        self.assertEqual(statuses[-1], "Команда требует уточнения")
        self.assertTrue(resumed)

    def test_no_unapproved_execution_or_command_substring_matching(self):
        src = ast.unparse(function_node("unresolved_activation_target"))
        self.assertIn("requested_program_target(text)", src)
        self.assertNotIn("subprocess", src)
        self.assertNotIn("eval(", src)


if __name__ == "__main__":
    unittest.main()
