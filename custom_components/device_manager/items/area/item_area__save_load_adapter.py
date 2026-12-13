"""Lädt und speichert Bereiche in HAs AreaRegistry (Class Scheme.md, 2.5, 3.1)."""

from typing import Final, override

from ...framework.error import ErrorNotFound, ErrorSource
from ...framework.ha import AreaEntry, AreaRegistry
from ...framework.item import EnumMemberSource
from ...framework.naming import checked_name
from ...framework.save_load_adapter import SaveLoadAdapter
from .item_area import ItemArea
from .item_area__member_key import AreaMemberKey

_KEY: Final = AreaMemberKey


class SaveLoadAdapterArea(SaveLoadAdapter[ItemArea]):
    """Einzige Quelle: HAs AreaRegistry; wir lesen und schreiben dort.

    Lehnt HA ab (``ValueError``, z. B. Name vergeben), wird daraus
    ``ErrorSource("ha_rejected")`` (1.10).
    """

    def __init__(self, *,
                 area_registry: AreaRegistry) -> None:
        self._area_registry: Final[AreaRegistry] = area_registry

    @override
    def exists(self, id: str) -> bool:
        return self._area_registry.async_get_area(id) is not None

    def create(self, *,
               name: str,
               icon: str | None,
               floor_id: str | None) -> ItemArea:
        """Neuer Bereich in HA; Name nach ``checked_name()``, HA vergibt die ID."""
        name = checked_name(name)
        try:
            entry = self._area_registry.async_create(name,
                                                     floor_id=floor_id,
                                                     icon=icon)
        except ValueError as err:
            raise _ha_rejected(err) from err
        return _from_entry(entry)

    def remove(self, area: ItemArea) -> None:
        """Bereich in HA löschen; Geräte und Entitäten verlieren ihn durch HA selbst."""
        self._area_registry.async_delete(area.id)

    @override
    def _read(self, id: str) -> ItemArea:
        entry = self._area_registry.async_get_area(id)
        if entry is None:
            raise ErrorNotFound(code="not_found",
                                message=f"Bereich {id} gibt es nicht")
        return _from_entry(entry)

    @override
    def _read_all(self) -> list[ItemArea]:
        return [_from_entry(entry)
                for entry in self._area_registry.async_list_areas()]

    @override
    def _write(self, item: ItemArea) -> None:
        """Bei einer Änderung alle drei Werte übergeben; HA übernimmt gleiche Werte unverändert."""
        if not item.changes(EnumMemberSource.HA):
            return
        try:
            self._area_registry.async_update(item.id,
                                             floor_id=item.get(_KEY.FLOOR_ID),
                                             icon=item.get(_KEY.ICON),
                                             name=item.get(_KEY.NAME))
        except ValueError as err:
            raise _ha_rejected(err) from err


def _from_entry(entry: AreaEntry) -> ItemArea:
    return ItemArea(id=entry.id,
                    name=entry.name,
                    icon=entry.icon,
                    floor_id=entry.floor_id)


def _ha_rejected(err: ValueError) -> ErrorSource:
    return ErrorSource(code="ha_rejected",
                       message=f"HA lehnt den Bereich ab: {err}")
