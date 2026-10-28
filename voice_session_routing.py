"""Безопасная маршрутизация реплик внутри голосовой сессии Nicholas."""

from dataclasses import dataclass
from voice_session import VoiceSession


@dataclass(frozen=True)
class VoiceTurn:
    kind: str
    command: str = ""


def classify_voice_turn(phrase: str, session: VoiceSession, now: float, *, has_wake: bool = False) -> VoiceTurn:
    if not isinstance(phrase, str):
        return VoiceTurn("ignore")
    words = phrase.strip()
    if not words:
        return VoiceTurn("ignore")
    if has_wake:
        session.start(now)
    elif not session.is_listening(now):
        return VoiceTurn("ignore")
    if VoiceSession.is_exit_phrase(words):
        session.close()
        return VoiceTurn("close")
    if not has_wake and not session.accept(now):
        return VoiceTurn("ignore")
    return VoiceTurn("command", words)
