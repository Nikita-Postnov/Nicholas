import unittest

from voice_session import VoiceSession


class VoiceSessionTests(unittest.TestCase):
    def test_second_and_third_commands_extend_session(self):
        session = VoiceSession(timeout_seconds=10)
        session.start(100)
        self.assertTrue(session.accept(109))
        self.assertTrue(session.accept(118))
        self.assertTrue(session.is_listening(127))
        self.assertFalse(session.is_listening(128))

    def test_timeouts_and_closed_session_cannot_execute(self):
        session = VoiceSession(timeout_seconds=5)
        self.assertFalse(session.accept(0))
        session.start(10)
        self.assertFalse(session.accept(15))
        self.assertFalse(session.active)
        self.assertFalse(session.accept(16))

    def test_explicit_exit(self):
        session = VoiceSession()
        session.start(1)
        self.assertTrue(session.is_exit_phrase("Спасибо, Николас!"))
        self.assertTrue(session.is_exit_phrase("Николас, спасибо"))
        self.assertFalse(session.is_exit_phrase("Николас, открой блокнот"))
        session.close()
        self.assertFalse(session.is_listening(2))

    def test_pause_during_own_speech_preserves_remaining_time(self):
        session = VoiceSession(timeout_seconds=10)
        session.start(100)
        session.pause(103)
        self.assertFalse(session.is_listening(200))
        self.assertFalse(session.accept(200))
        self.assertTrue(session.resume(200))
        self.assertTrue(session.is_listening(206))
        self.assertFalse(session.is_listening(207))

    def test_close_during_pause_cannot_resume(self):
        session = VoiceSession()
        session.start(1)
        session.pause(2)
        session.close()
        self.assertFalse(session.resume(3))

    def test_reject_invalid_timing(self):
        with self.assertRaises(ValueError):
            VoiceSession(timeout_seconds=-1)
        with self.assertRaises(ValueError):
            VoiceSession().start(float("nan"))


if __name__ == "__main__":
    unittest.main()
