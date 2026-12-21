"""Zeitstempel in einem gleitenden Zeitfenster (Class Scheme.md, 3.14.1).
Allgemeiner Sliding-Window-Zähler ohne fachliches Wissen.
``_timestamps`` ist eine Warteschlange (C#: ``Queue<double>``): neue hinten
dazu, veraltete fallen vorne heraus. Die Zeit kommt als Parameter, damit
Tests sie vorgeben können.
"""

from collections import deque
from typing import Final


class TimestampHistory:
    """Zeitstempel in einem gleitenden Zeitfenster (Class Scheme.md, 3.14.1)."""

    # getter
    # region
    @property
    def limit_exceeded(self) -> bool:
        """Mehr als ``_limit`` Zeitstempel im Fenster."""
        return len(self._timestamps) > self._limit
    # endregion

    # new
    # region
    def __init__(self, *, limit: int, window_seconds: float) -> None:
        """``limit`` Zeitstempel sind im Fenster von ``window_seconds`` Sekunden noch erlaubt."""
        self._limit: Final[int] = limit
        self._window_seconds: Final[float] = window_seconds
        self._timestamps: Final[deque[float]] = deque()
    # endregion

    # methods
    # region
    def register(self, now: float) -> None:
        """Zeitstempel anhängen, dann alle entfernen, die älter als das Fenster sind."""
        self._timestamps.append(now)
        while self._timestamps[0] < now - self._window_seconds:
            self._timestamps.popleft()

    def clear(self) -> None:
        """Alles vergessen."""
        self._timestamps.clear()
    # endregion
