"""Service für Items aus HA, deren Daten das Löschen in HA überleben (Class Scheme.md, 3.3)."""

import asyncio
from abc import abstractmethod
from collections.abc import Callable
from datetime import datetime
from typing import Any, Final

from ..item import ItemDeletable
from ..save_load_adapter import SaveLoadAdapterDeletable
from ..sync import Sync
from .service import Service


class ServiceDeletable[T: ItemDeletable](Service):
    """Service für Items aus HA, deren Daten das Löschen in HA überleben (Class Scheme.md, 3.3)."""

    # getter
    # region
    @property
    @abstractmethod
    def _save_load_adapter_deletable(self) -> SaveLoadAdapterDeletable[T, Any]:
        """SaveLoadAdapter der Ableitung; sie hält ihn mit vollem Typ."""
    # endregion

    # new
    # region
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 now: Callable[[], datetime]) -> None:
        """``now`` liefert die aktuelle Zeit für Löschzeitpunkt und Frist.
        ``lock``, ``syncs`` und ``notify_updated`` gehören zum Rahmen von ``Service``.
        """
        super().__init__(lock=lock, syncs=syncs, notify_updated=notify_updated)
        self._now: Final = now
    # endregion

    # methods
    # region
    async def discard_expired(self) -> None:
        """Daten aller in HA gelöschten Items mit abgelaufener Frist endgültig entfernen."""
        async def work() -> None:
            now = self._now()
            for item in self._save_load_adapter_deletable.load_all():
                if not item.exists and item.is_expired(now):
                    self._save_load_adapter_deletable.discard(item)
        await self._run(work)

    def _mark_deleted(self, items: list[T]) -> bool:
        """In HA fehlende Items bekommen ``deleted_at``; ``True``, wenn sich etwas geändert hat."""
        now = self._now()
        changed = False
        for item in items:
            if not item.exists and item.mark_deleted(now):
                self._save_load_adapter_deletable.save(item)
                changed = True
        return changed

    def _restore(self, item: T) -> None:
        """Item ist wieder in HA: ``deleted_at`` zurücksetzen, danach Soll gegen Ist (3.14.3)."""
        if item.restore():
            self._save_load_adapter_deletable.save(item)
        self._save_load_adapter_deletable.apply_overridden(item)
    # endregion
