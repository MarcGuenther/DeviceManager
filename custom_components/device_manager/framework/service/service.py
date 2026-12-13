"""Basis aller Services (Class Scheme.md, 1.11, 3.3)."""

import asyncio
from abc import ABC
from collections.abc import Awaitable, Callable
from typing import Final

from ..sync import Sync


class Service(ABC):  # noqa: B024 – abstrakt ohne abstrakte Methode, Ableitungen liefern nur die Work
    """Gibt jedem ändernden Durchlauf denselben Rahmen (Execute-Around).

    C#: wie eine Basisklasse, deren geschützte Methode ``RunAsync(Func<Task> work)``
    Lock, Syncs und Event um die Work legt. Getter laufen nie über ``_run()``.
    """

    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None]) -> None:
        self._lock: Final[asyncio.Lock] = lock
        self._syncs: Final[tuple[Sync, ...]] = syncs
        self._notify_updated: Final[Callable[[], None]] = notify_updated

    async def _run[R](self,
                      work: Callable[[], Awaitable[R]]) -> R:
        """Lock holen → Work → alle Syncs der Reihe nach → Event → Lock freigeben.

        Liefert das Ergebnis der Work (z. B. das angelegte Item; meist ``None``).
        Wirft die Work oder ein Sync, laufen weder die übrigen Syncs noch das
        Event; der Fehler geht an den Eingang, der Lock wird freigegeben.
        """
        async with self._lock:
            result = await work()
            for sync in self._syncs:
                await sync.run()
            self._notify_updated()
            return result
