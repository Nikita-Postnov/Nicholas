"""Локальное состояние непрерывного голосового диалога Nicholas."""

from dataclasses import dataclass
import math
import re


@dataclass
class VoiceSession:
    timeout_seconds: float = 12.0
    active: bool = False
    deadline: float = 0.0
    paused_at: float | None = None

    def __post_init__(self):
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("Тайм-аут должен быть положительным конечным числом")

    def start(self, now: float) -> None:
        self._check_time(now)
        self.active = True
        self.paused_at = None
        self.deadline = now + self.timeout_seconds

    def accept(self, now: float) -> bool:
        self._check_time(now)
        if not self.active or self.paused_at is not None:
            return False
        if now >= self.deadline:
            self.close()
            return False
        self.deadline = now + self.timeout_seconds
        return True

    def is_listening(self, now: float) -> bool:
        self._check_time(now)
        if self.active and self.paused_at is None and now >= self.deadline:
            self.close()
        return self.active and self.paused_at is None

    def pause(self, now: float) -> None:
        self._check_time(now)
        if self.active and self.paused_at is None:
            self.paused_at = now

    def resume(self, now: float) -> bool:
        self._check_time(now)
        if not self.active or self.paused_at is None:
            return False
        self.deadline += max(0.0, now - self.paused_at)
        self.paused_at = None
        return True

    def close(self) -> None:
        self.active = False
        self.deadline = 0.0
        self.paused_at = None

    @staticmethod
    def _check_time(now: float) -> None:
        if not isinstance(now, (int, float)) or not math.isfinite(now):
            raise ValueError("Некорректное время")

    @staticmethod
    def is_exit_phrase(phrase: str) -> bool:
        if not isinstance(phrase, str):
            return False
        normalized = " ".join(re.sub(r"[,!?;:.]+", " ", phrase.casefold().replace("ё", "е")).split())
        return normalized in {"спасибо николас", "николас спасибо", "спасибо ник", "ник спасибо", "закончи диалог", "хватит слушать"}
