import unittest
from voice_session import VoiceSession
from voice_session_routing import classify_voice_turn


class RoutingTests(unittest.TestCase):
    def test_multiple_turns_after_one_wake(self):
        session = VoiceSession(timeout_seconds=10)
        self.assertEqual(classify_voice_turn("открой калькулятор", session, 100, has_wake=True).kind, "command")
        self.assertEqual(classify_voice_turn("сверни окно", session, 108).kind, "command")
        self.assertEqual(classify_voice_turn("открой блокнот", session, 117).command, "открой блокнот")
        self.assertEqual(classify_voice_turn("открой браузер", session, 128).kind, "ignore")

    def test_no_activation_without_wake(self):
        self.assertEqual(classify_voice_turn("открой калькулятор", VoiceSession(), 100).kind, "ignore")

    def test_exit_and_reactivation(self):
        session = VoiceSession()
        classify_voice_turn("привет", session, 1, has_wake=True)
        self.assertEqual(classify_voice_turn("Спасибо, Николас!", session, 2).kind, "close")
        self.assertEqual(classify_voice_turn("открой калькулятор", session, 3).kind, "ignore")
        self.assertEqual(classify_voice_turn("открой калькулятор", session, 4, has_wake=True).kind, "command")

    def test_no_compound_execution_or_implicit_approval(self):
        session = VoiceSession()
        turn = classify_voice_turn("выключи компьютер и удали файл", session, 0, has_wake=True)
        self.assertEqual(turn.kind, "command")
        self.assertEqual(turn.command, "выключи компьютер и удали файл")


if __name__ == "__main__":
    unittest.main()
