"""Ändert Etagen, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.6, 3.3).
Der Name ist unter allen Etagen nur einmal erlaubt, sonst bekommt er einen Zähler.
"""

import asyncio
from collections.abc import Callable
from typing import Final

from ...framework.converter import (CONVERTER_JSON_INT_NULLABLE,
                                    CONVERTER_JSON_STR,
                                    CONVERTER_JSON_STR_NULLABLE,
                                    JsonValueType)
from ...framework.error import ErrorRule
from ...framework.naming import checked_name, unique_name
from ...framework.service import Service
from ...framework.sync import Sync
from .item_floor import ItemFloor
from .item_floor__member_key import FloorMemberKey
from .item_floor__save_load_adapter import SaveLoadAdapterFloor


class ServiceFloor(Service):
    """Ändert Etagen, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.6, 3.3)."""

    # new
    # region
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_floor: SaveLoadAdapterFloor) -> None:
        """``save_load_adapter_floor`` lädt und speichert die Etagen.
        ``lock``, ``syncs`` und ``notify_updated`` gehören zum Rahmen von ``Service``.
        """
        super().__init__(lock=lock, syncs=syncs, notify_updated=notify_updated)
        self._save_load_adapter_floor: Final[SaveLoadAdapterFloor] = save_load_adapter_floor
    # endregion

    # methods
    # region
    async def create(self, *, name: str, icon: str | None, level: int | None) -> ItemFloor:
        """Neue Etage in HA; bei gleichem Namen mit Zähler."""
        async def work() -> ItemFloor:
            free = self._free_name(checked_name(name), own_id=None)
            return self._save_load_adapter_floor.create(name=free, icon=icon, level=level)
        return await self._run(work)

    async def update(self, floor_id: str, values: dict[str, JsonValueType]) -> None:
        """``name`` (mit Zähler), ``icon``, ``level``; ein anderer Schlüssel → ``ErrorRule``."""
        async def work() -> None:
            floor = self._save_load_adapter_floor.load(floor_id)
            for key, value in values.items():
                match key:
                    case FloorMemberKey.NAME.name:
                        name = checked_name(CONVERTER_JSON_STR.from_json(value))
                        floor.rename(self._free_name(name, own_id=floor_id))
                    case FloorMemberKey.ICON.name:
                        floor.set(FloorMemberKey.ICON, CONVERTER_JSON_STR_NULLABLE.from_json(value))
                    case FloorMemberKey.LEVEL.name:
                        floor.set(FloorMemberKey.LEVEL, CONVERTER_JSON_INT_NULLABLE.from_json(value))
                    case _:
                        raise ErrorRule(code="key_invalid", message=f"{key} lässt sich an einer Etage nicht ändern")
            self._save_load_adapter_floor.save(floor)
        await self._run(work)

    async def delete(self, floor_id: str) -> None:
        """Etage in HA löschen; ihre Bereiche verlieren die Etage durch HA selbst."""
        async def work() -> None:
            floor = self._save_load_adapter_floor.load(floor_id)
            self._save_load_adapter_floor.remove(floor)
        await self._run(work)

    async def handle_changed(self, floor_id: str) -> None:
        """Etage in HA geändert oder gelöscht: leere Work, der Rahmen lässt die Syncs laufen."""
        async def work() -> None:
            pass
        await self._run(work)

    def _free_name(self, name: str, *, own_id: str | None) -> str:
        """Name unter allen Etagen nur einmal, sonst Zähler; ``own_id`` ist die eigene Etage."""
        taken = [floor.get(FloorMemberKey.NAME) for floor in self._save_load_adapter_floor.load_all()
                 if floor.id != own_id]
        return unique_name(name, taken)
    # endregion
