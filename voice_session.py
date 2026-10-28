"""Локальное состояние непрерывного голосового диалога Nicholas."""

from dataclasses import dataclass
import math
import re


@dataclass
class VoiceSession:
    timeout_seconds: float = 12.0
    active: bool = False
    deadline: float = 0.0

    def __post_init__(self):
        if not math.isfinite(self.timeout_seconds) or self.timeout_seconds <= 0:
            raise ValueError("Тайм-аут должен быть положительным конечным числом")

    def start(self, now: float) -> None:
        self._check_time(now)
        self.active = True
        self.deadline = now + self.timeout_seconds

    def accept(self, now: float) -> bool:
        self._check_time(now)
        if not self.active:
            return False
        if now >= self.deadline:
            self.close()
            return False
        self.deadline = now + self.timeout_seconds
        return True

    def is_listening(self, now: float) -> bool:
        self._check_time(now)
        if self.active and now >= self.deadline:
            self.close()
        return self.active

    def close(self) -> None:
        self.active = False
        self.deadline = 0.0

    @staticmethod
    def _check_time(now: float) -> None:
        if not isinstance(now, (int, float)) or not math.isfinite(now):
            raise ValueError("Некорректное время")

    @staticmethod
    def is_exit_phrase(phrase: str) -> bool:
        if not isinstance(phrase, str):
            return False
        normalized = " ".join(re.sub(r"[,!?;:.]+", " ", phrase.casefold().replace("ё", "е")).split())
        return normalized in {"спасибо николас", "николас спасибо", "закончи диалог", "хватит слушать"}
