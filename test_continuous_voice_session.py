import ast
import pathlib
import unittest

SOURCE = pathlib.Path(__file__).with_name("Nicholas.py")
TREE = ast.parse(SOURCE.read_text(encoding="utf-8-sig"))
DIALOG = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
              and node.name == "NPCoreChatDialog")
APP = next(node for node in TREE.body if isinstance(node, ast.ClassDef)
           and node.name == "NicholasApp")


def method(owner, name):
    return ast.unparse(next(node for node in owner.body
                            if isinstance(node, ast.FunctionDef) and node.name == name))


class ContinuousVoiceSessionTests(unittest.TestCase):
    def test_session_starts_with_exactly_thirty_seconds(self):
        source = method(DIALOG, "begin_continuous_session")
        self.assertIn("time.monotonic() + 30.0", source)
        self.assertIn("self.app.wake.pause()", source)
        self.assertIn("QTimer.singleShot", source)

    def test_subsequent_phrase_extends_session_and_exit_ends(self):
        source = method(DIALOG, "_conversation_heard")
        self.assertIn("спасибо николас", source)
        self.assertIn("self.end_continuous_session()", source)
        self.assertIn("time.monotonic() + 30.0", source)

    def test_silent_expiry_and_microphone_single_owner(self):
        tick = method(DIALOG, "_conversation_tick")
        self.assertIn("self.end_continuous_session()", tick)
        self.assertIn("not self._voice_running", tick)
        self.assertIn("not self._voice_request", tick)
        self.assertIn("not self._voice_action", tick)
        self.assertIn("self._start_voice()", tick)

    def test_closing_dialog_ends_session(self):
        for name in ("hideEvent", "closeEvent"):
            self.assertIn("self.end_continuous_session()", method(DIALOG, name))
        self.assertIn("self.app.wake.resume()", method(DIALOG, "end_continuous_session"))

    def test_wake_start_and_manual_stop(self):
        self.assertIn("self._npcore_chat.begin_continuous_session()",
                      method(APP, "_on_wake_detected"))
        self.assertIn("self.end_continuous_session()", method(DIALOG, "toggle_voice"))
        self.assertIn("_conversation_heard", method(DIALOG, "voice_result"))

if __name__ == "__main__":
    unittest.main()
