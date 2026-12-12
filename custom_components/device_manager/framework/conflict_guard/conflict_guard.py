"""Schutz vor einem Hin und Her mit einem anderen Werkzeug (Class Scheme.md, 3.14.2)."""

import time
from typing import Final

from ..timestamp_history import TimestampHistory


class ConflictGuard:
    """Entscheidet, wann ein Ziel aufgegeben wird.

    Schlüssel ist Art und ID des Ziels (``"device:<id>"``, ``"entity:<id>"``).
    Aufgegeben bleibt ein Ziel bis zum Neustart der Integration; nur im
    Arbeitsspeicher. ``DeviceManager`` übergibt ``limit=5``, ``window_seconds=30``.
    """

    def __init__(self, *,
                 limit: int,
                 window_seconds: float) -> None:
        self._limit: Final[int] = limit
        self._window_seconds: Final[float] = window_seconds
        self._histories: Final[dict[str, TimestampHistory]] = {}
        self._given_up: Final[set[str]] = set()

    @property
    def given_up(self) -> frozenset[str]:
        """Alle aufgegebenen Schlüssel, für die Übersicht im Panel."""
        return frozenset(self._given_up)

    def register(self, target_key: str) -> bool:
        """Fremde Änderung am Ziel vermerken; ``False``, wenn das Ziel aufgegeben ist."""
        if target_key in self._given_up:
            return False
        history = self._histories.setdefault(target_key,
                                             TimestampHistory(limit=self._limit,
                                                              window_seconds=self._window_seconds))
        history.register(time.monotonic())
        if history.limit_exceeded:
            self._given_up.add(target_key)
            del self._histories[target_key]
            return False
        return True

    def is_given_up(self, target_key: str) -> bool:
        """Für die SaveLoadAdapter und ``SyncEntity``."""
        return target_key in self._given_up

    def clear(self) -> None:
        """Alles vergessen, auch die aufgegebenen Ziele."""
        self._histories.clear()
        self._given_up.clear()
