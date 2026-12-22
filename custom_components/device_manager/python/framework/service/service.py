"""Basis aller Services.
Gibt jedem ändernden Durchlauf denselben Rahmen (Execute-Around).
C#: wie eine Basisklasse, deren geschützte Methode ``RunAsync(Func<Task> work)``
Lock, Syncs und Event um die Work legt. Getter laufen nie über ``_run()``.
"""

import asyncio
import logging
import time
from abc import ABC
from collections.abc import Awaitable, Callable
from typing import Final

from ..sync import Sync

_LOGGER: Final = logging.getLogger(__name__)


class Service(ABC):  # noqa: B024 – abstrakt ohne abstrakte Methode, Ableitungen liefern nur die Work
    """Basis aller Services."""

    # new
    # region
    def __init__(self, *, lock: asyncio.Lock, syncs: tuple[Sync, ...], notify_updated: Callable[[], None]) -> None:
        """``lock`` teilen sich alle Services, es läuft also immer nur ein Durchlauf.
        ``syncs`` laufen nach jeder Work in dieser Reihenfolge, danach meldet ``notify_updated`` die Änderung.
        """
        self._lock: Final[asyncio.Lock] = lock
        self._syncs: Final[tuple[Sync, ...]] = syncs
        self._notify_updated: Final[Callable[[], None]] = notify_updated
    # endregion

    # methods
    # region
    async def _run[R](self, work: Callable[[], Awaitable[R]]) -> R:
        """Lock holen → Work → alle Syncs der Reihe nach → Event → Lock freigeben.
        Liefert das Ergebnis der Work (z. B. das angelegte Item; meist ``None``).
        Wirft die Work oder ein Sync, laufen weder die übrigen Syncs noch das
        Event; der Fehler geht an den Eingang, der Lock wird freigegeben.
        """
        async with self._lock:
            start = time.monotonic()
            result = await work()
            await self._finish(work.__qualname__, start)
            return result

    async def _run_if_changed(self, work: Callable[[], Awaitable[bool]]) -> None:
        """Wie ``_run``, aber Syncs und Event nur, wenn die Work etwas geändert hat (``True``).
        Für Eingänge aus HA, deren Ereignis oft nur das Echo unserer eigenen
        Änderung ist: Dann tut die Work nichts, und alle Syncs wären umsonst.
        Braucht die fremde Änderung selbst die Syncs (z. B. der neue Name einer Person für ihr
        Label), ist ``_run`` richtig, auch wenn die Work nichts tut (E37).
        """
        async with self._lock:
            start = time.monotonic()
            if await work():
                await self._finish(work.__qualname__, start)

    async def _finish(self, name: str, start: float) -> None:
        """Alle Syncs der Reihe nach (E12), dann das Event; Dauer auf Debug-Stufe ins Log."""
        durations = [f"work {time.monotonic() - start:.3f}s"]
        for sync in self._syncs:
            sync_start = time.monotonic()
            await sync.run()
            durations.append(f"{type(sync).__name__} {time.monotonic() - sync_start:.3f}s")
        self._notify_updated()
        _LOGGER.debug("Durchlauf %s: %s, gesamt %.3fs",
                      name.removesuffix(".<locals>.work"),
                      ", ".join(durations),
                      time.monotonic() - start)
    # endregion
