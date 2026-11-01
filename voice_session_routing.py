"""Безопасная маршрутизация реплик внутри голосовой сессии Nicholas."""

from dataclasses import dataclass
import re

from voice_session import VoiceSession


_WAKE = re.compile(r"(?<!\w)(?:николас|ник)(?!\w)", re.IGNORECASE)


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
    match = _WAKE.search(words.casefold().replace("ё", "е"))
    if has_wake:
        if match is not None:
            words = words[match.end():].lstrip(" ,:;.!?-—")
        session.start(now)
    elif not session.is_listening(now):
        return VoiceTurn("ignore")
    if not words:
        return VoiceTurn("listen")
    if VoiceSession.is_exit_phrase(phrase) or VoiceSession.is_exit_phrase(words):
        session.close()
        return VoiceTurn("close")
    if not has_wake and not session.accept(now):
        return VoiceTurn("ignore")
    return VoiceTurn("command", words)
