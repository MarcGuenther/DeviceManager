"""Basis der Eingänge für HA-Events (Class Scheme.md, 1.12, 3.11).
Übersetzt HA-Events in Service-Aufrufe (C#: Event-Handler in einem ``IHostedService``).
HA kennt die Tasks und wartet beim Herunterfahren auf sie.
"""

import asyncio
import logging
from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, Final

from ..error import Error

_LOGGER: Final = logging.getLogger(__name__)


class Listener(ABC):
    """Basis der Eingänge für HA-Events (Class Scheme.md, 1.12, 3.11)."""

    # member
    # region
    _DELAY: Final = 1.0
    """Wartezeit verzögerter Aufrufe in Sekunden."""
    # endregion

    # new
    # region
    def __init__(self, *, create_task: Callable[[Coroutine[Any, Any, None]], object]) -> None:
        """``create_task`` startet einen Aufruf als Task (in HA ``hass.async_create_task``)."""
        self._create_task: Final[Callable[[Coroutine[Any, Any, None]], object]] = create_task
        self._unsubscribes: Final[list[Callable[[], None]]] = []
        self._pending: Final[dict[str, asyncio.TimerHandle]] = {}
    # endregion

    # methods
    # region
    @abstractmethod
    def start(self) -> None:
        """Events anmelden; die Abmelde-Funktionen in ``_unsubscribes`` ablegen."""

    def stop(self) -> None:
        """Events abmelden und wartende verzögerte Aufrufe verwerfen."""
        for unsubscribe in self._unsubscribes:
            unsubscribe()
        self._unsubscribes.clear()
        for handle in self._pending.values():
            handle.cancel()
        self._pending.clear()

    def _call(self, call: Callable[[], Awaitable[None]]) -> None:
        """Service-Aufruf als Task starten; ``Error`` landet als Warnung im Log."""
        self._create_task(self._guarded(call))

    def _call_delayed(self, key: str, call: Callable[[], Awaitable[None]]) -> None:
        """Wie ``_call``, aber erst nach ``_DELAY``; ein neuer Aufruf mit demselben Schlüssel ersetzt den wartenden."""
        if key in self._pending:
            self._pending.pop(key).cancel()

        def fire() -> None:
            del self._pending[key]
            self._call(call)
        self._pending[key] = asyncio.get_running_loop().call_later(self._DELAY, fire)

    @staticmethod
    async def _guarded(call: Callable[[], Awaitable[None]]) -> None:
        """Aufruf abwarten; ``Error`` als Warnung ins Log, Programmfehler laufen weiter (1.10)."""
        try:
            await call()
        except Error as err:
            _LOGGER.warning("%s: %s", err.code, err.message)
    # endregion
