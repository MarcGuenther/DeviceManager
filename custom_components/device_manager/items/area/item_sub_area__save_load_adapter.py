"""Lädt und speichert Unterbereiche in unserer Datei (Class Scheme.md, 2.5, 3.1)."""

from typing import Final, override
from uuid import uuid4

from ...framework.converter import CONVERTER_JSON_STR, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorNotFound
from ...framework.item import EnumMemberSource
from ...framework.save_load_adapter import SaveLoadAdapter
from ...framework.source import EnumSourceFileSection, SourceFile
from .item_sub_area import ItemSubArea
from .item_sub_area__member_key import SubAreaMemberKey

_SECTION: Final = EnumSourceFileSection.SUB_AREAS
_KEY: Final = SubAreaMemberKey


class SaveLoadAdapterSubArea(SaveLoadAdapter[ItemSubArea]):
    """Einzige Quelle: Abschnitt ``sub_areas`` in ``SourceFile``.

    ``parent_id`` und ``name`` sind Pflicht, sonst
    ``ErrorSource("data_invalid")``; fehlende übrige Schlüssel gelten als ``None``.
    """

    def __init__(self, *,
                 source_file: SourceFile) -> None:
        self._source_file: Final[SourceFile] = source_file

    @override
    def exists(self, id: str) -> bool:
        return self._source_file.entry(_SECTION, id) is not None

    def load_children(self, parent_id: str) -> list[ItemSubArea]:
        """Unterbereiche eines Hauptbereichs, sortiert nach Name (Groß-/Kleinschreibung zählt nicht)."""
        children = [sub_area for sub_area in self.load_all()
                    if sub_area.get(_KEY.PARENT_ID) == parent_id]
        return sorted(children,
                      key=lambda sub_area: (sub_area.get(_KEY.NAME).casefold(), sub_area.id))

    def find_by_ha_area(self, ha_area_id: str) -> ItemSubArea | None:
        """Unterbereich, dessen HA-Bereich ``ha_area_id`` ist (höchstens einer, 2.5.1)."""
        for sub_area in self.load_all():
            if sub_area.get(_KEY.HA_AREA_ID) == ha_area_id:
                return sub_area
        return None

    def create(self, *,
               parent_id: str,
               name: str,
               icon: str | None,
               color: str | None) -> ItemSubArea:
        """Neuer Unterbereich mit eigener ID, noch ohne HA-Bereich; den legt ``SyncArea`` an."""
        sub_area = ItemSubArea(id=uuid4().hex,
                               parent_id=parent_id,
                               ha_area_id=None,
                               name=name,
                               icon=icon,
                               color=color,
                               ha_name=None)
        sub_area.rename(name)
        sub_area.accept_changes()
        values: dict[str, JsonValueType] = {
            _KEY.PARENT_ID.name: CONVERTER_JSON_STR.to_json(parent_id),
            _KEY.NAME.name: CONVERTER_JSON_STR.to_json(sub_area.get(_KEY.NAME))}
        if icon is not None:
            values[_KEY.ICON.name] = CONVERTER_JSON_STR_NULLABLE.to_json(icon)
        if color is not None:
            values[_KEY.COLOR.name] = CONVERTER_JSON_STR_NULLABLE.to_json(color)
        self._source_file.set_values(_SECTION,
                                     sub_area.id,
                                     values)
        return sub_area

    def remove(self, sub_area: ItemSubArea) -> None:
        """Eintrag löschen; Geräte und HA-Bereich ordnet ``ServiceArea``."""
        self._source_file.remove_entry(_SECTION,
                                       sub_area.id)

    @override
    def _read(self, id: str) -> ItemSubArea:
        entry = self._source_file.entry(_SECTION, id)
        if entry is None:
            raise ErrorNotFound(code="not_found",
                                message=f"Unterbereich {id} gibt es nicht")
        return self._from_entry(id,
                                entry)

    @override
    def _read_all(self) -> list[ItemSubArea]:
        return [self._from_entry(id, entry)
                for id, entry in self._source_file.section(_SECTION).items()]

    @override
    def _write(self, item: ItemSubArea) -> None:
        values = item.changes_json(EnumMemberSource.DM)
        if values:
            self._source_file.set_values(_SECTION,
                                         item.id,
                                         values)

    @staticmethod
    def _from_entry(id: str,
                    entry: dict[str, JsonValueType]) -> ItemSubArea:
        """Pflichtschlüssel fehlen → ``TypeError`` (``entry.get`` liefert ``None``)."""
        return ItemSubArea(id=id,
                           parent_id=CONVERTER_JSON_STR.from_json(entry.get(_KEY.PARENT_ID.name)),
                           ha_area_id=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.HA_AREA_ID.name)),
                           name=CONVERTER_JSON_STR.from_json(entry.get(_KEY.NAME.name)),
                           icon=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.ICON.name)),
                           color=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.COLOR.name)),
                           ha_name=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.HA_NAME.name)))
