"""Lädt und speichert Etagen in HAs FloorRegistry.
Einzige Quelle: HAs FloorRegistry; wir lesen und schreiben dort.
Lehnt HA ab (``ValueError``, z. B. Name vergeben), wird daraus
``ErrorSource("ha_rejected")``.
"""

from typing import Final, override

from ...framework.error import ErrorNotFound, ErrorSource
from ...framework.ha import FloorEntry, FloorRegistry
from ...framework.item import EnumMemberSource
from ...framework.naming import checked_name
from ...framework.save_load_adapter import SaveLoadAdapter
from .item_floor import ItemFloor
from .item_floor__member_key import FloorMemberKey


class SaveLoadAdapterFloor(SaveLoadAdapter[ItemFloor]):
    """Lädt und speichert Etagen in HAs FloorRegistry."""

    # new
    # region
    def __init__(self, *, floor_registry: FloorRegistry) -> None:
        """``floor_registry`` ist die einzige Quelle."""
        self._floor_registry: Final[FloorRegistry] = floor_registry
    # endregion

    # methods
    # region
    @override
    def exists(self, id: str) -> bool:
        return self._floor_registry.async_get_floor(id) is not None

    def create(self, *, name: str, icon: str | None, level: int | None) -> ItemFloor:
        """Neue Etage in HA; Name nach ``checked_name()``, HA vergibt die ID."""
        name = checked_name(name)
        try:
            entry = self._floor_registry.async_create(name, icon=icon, level=level)
        except ValueError as err:
            raise _ha_rejected(name, err) from err
        return _from_entry(entry)

    def remove(self, floor: ItemFloor) -> None:
        """Etage in HA löschen; ihre Bereiche verlieren die Etage durch HA selbst."""
        self._floor_registry.async_delete(floor.id)

    @override
    def _read(self, id: str) -> ItemFloor:
        entry = self._floor_registry.async_get_floor(id)
        if entry is None:
            raise ErrorNotFound(code="not_found", message=f"Etage {id} gibt es nicht")
        return _from_entry(entry)

    @override
    def _read_all(self) -> list[ItemFloor]:
        return [_from_entry(entry) for entry in self._floor_registry.async_list_floors()]

    @override
    def _write(self, item: ItemFloor) -> None:
        """Bei einer Änderung alle drei Werte übergeben; HA übernimmt gleiche Werte unverändert."""
        if not item.changes(EnumMemberSource.HA): return
        try:
            self._floor_registry.async_update(item.id,
                                              name=item.get(FloorMemberKey.NAME),
                                              icon=item.get(FloorMemberKey.ICON),
                                              level=item.get(FloorMemberKey.LEVEL))
        except ValueError as err:
            raise _ha_rejected(item.get(FloorMemberKey.NAME), err) from err
    # endregion


def _from_entry(entry: FloorEntry) -> ItemFloor:
    return ItemFloor(id=entry.floor_id, name=entry.name, icon=entry.icon, level=entry.level)


def _ha_rejected(name: str, err: ValueError) -> ErrorSource:
    """``name`` nennt in der Meldung die Etage."""
    return ErrorSource(code="ha_rejected", message=f"HA lehnt die Etage „{name}“ ab: {err}")
