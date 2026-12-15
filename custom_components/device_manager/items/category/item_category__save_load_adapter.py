"""Lädt und speichert Kategorien in unserer Datei (Class Scheme.md, 2.4, 3.1)."""

from typing import Final, override
from uuid import uuid4

from ...framework.converter import (CONVERTER_JSON_BOOL_NULLABLE,
                                    CONVERTER_JSON_INT,
                                    CONVERTER_JSON_STR,
                                    CONVERTER_JSON_STR_NULLABLE,
                                    JsonValueType)
from ...framework.error import ErrorNotFound
from ...framework.item import EnumMemberSource
from ...framework.save_load_adapter import SaveLoadAdapter
from ...framework.source import EnumSourceFileSection, SourceFile
from .item_category import ItemCategory
from .item_category__member_key import CategoryMemberKey


class SaveLoadAdapterCategory(SaveLoadAdapter[ItemCategory]):
    """Lädt und speichert Kategorien in unserer Datei (Class Scheme.md, 2.4, 3.1)."""

    # member
    # region
    DEFAULT_ICON: Final = "mdi:devices"
    _SECTION: Final = EnumSourceFileSection.CATEGORIES
    # endregion

    # new
    # region
    def __init__(self, *, source_file: SourceFile) -> None:
        """``source_file`` ist die einzige Quelle, darin der Abschnitt ``categories``."""
        self._source_file: Final[SourceFile] = source_file
    # endregion

    # methods
    # region
    @override
    def exists(self, id: str) -> bool:
        return self._source_file.entry(self._SECTION, id) is not None

    def load_children(self, parent_id: str | None) -> list[ItemCategory]:
        """Geschwister unter ``parent_id`` (``None`` = Hauptkategorien), sortiert nach ``position``."""
        children = [category for category in self.load_all() if category.get(CategoryMemberKey.PARENT_ID) == parent_id]
        return sorted(children, key=lambda category: (category.get(CategoryMemberKey.POSITION), category.id))

    def load_ancestors(self, category_id: str) -> tuple[ItemCategory, ...]:
        """Elternteil zuerst, Hauptkategorie zuletzt; ohne die Kategorie selbst.
        Ein unbekannter Elternteil beendet die Kette (die Kategorie gilt dann
        als Hauptkategorie, 2.4.1), ebenso ein Kreis in einer beschädigten Datei.
        """
        ancestors: list[ItemCategory] = []
        seen = {category_id}
        parent_id = self.load(category_id).get(CategoryMemberKey.PARENT_ID)
        while parent_id is not None and parent_id not in seen and self.exists(parent_id):
            parent = self.load(parent_id)
            ancestors.append(parent)
            seen.add(parent_id)
            parent_id = parent.get(CategoryMemberKey.PARENT_ID)
        return tuple(ancestors)

    def create(self, *, name: str, icon: str | None, parent_id: str | None, position: int) -> ItemCategory:
        """Neue Kategorie mit eigener ID; Name nach den Regeln von ``rename()``, ohne Icon ``DEFAULT_ICON``."""
        category = ItemCategory(id=uuid4().hex,
                                name=name,
                                icon=icon or self.DEFAULT_ICON,
                                parent_id=parent_id,
                                position=position,
                                color=None,
                                ha_label=None,
                                offer_areas=None,
                                offer_labels=None,
                                offer_persons=None)
        category.rename(name)
        category.accept_changes()
        values: dict[str, JsonValueType] = {
            CategoryMemberKey.NAME.name: CONVERTER_JSON_STR.to_json(category.get(CategoryMemberKey.NAME)),
            CategoryMemberKey.ICON.name: CONVERTER_JSON_STR.to_json(category.get(CategoryMemberKey.ICON)),
            CategoryMemberKey.POSITION.name: CONVERTER_JSON_INT.to_json(position)}
        if parent_id is not None:
            values[CategoryMemberKey.PARENT_ID.name] = CONVERTER_JSON_STR_NULLABLE.to_json(parent_id)
        self._source_file.set_values(self._SECTION, category.id, values)
        return category

    def remove(self, category: ItemCategory) -> None:
        """Nur den Eintrag löschen; Geschwister und Geräte der Kategorie bleiben unverändert."""
        self._source_file.remove_entry(self._SECTION, category.id)

    @override
    def _read(self, id: str) -> ItemCategory:
        entry = self._source_file.entry(self._SECTION, id)
        if entry is None:
            raise ErrorNotFound(code="not_found", message=f"Kategorie {id} gibt es nicht")
        return self._from_entry(id, entry)

    @override
    def _read_all(self) -> list[ItemCategory]:
        return [self._from_entry(id, entry) for id, entry in self._source_file.section(self._SECTION).items()]

    @override
    def _write(self, item: ItemCategory) -> None:
        values = item.changes_json(EnumMemberSource.DM)
        if values:
            self._source_file.set_values(self._SECTION, item.id, values)

    @staticmethod
    def _from_entry(id: str, entry: dict[str, JsonValueType]) -> ItemCategory:
        """``name``, ``icon`` und ``position`` sind Pflicht, sonst ``TypeError``; der Rest darf fehlen (``None``)."""
        name = CONVERTER_JSON_STR.from_json(entry.get(CategoryMemberKey.NAME.name))
        icon = CONVERTER_JSON_STR.from_json(entry.get(CategoryMemberKey.ICON.name))
        parent_id = CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(CategoryMemberKey.PARENT_ID.name))
        position = CONVERTER_JSON_INT.from_json(entry.get(CategoryMemberKey.POSITION.name))
        color = CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(CategoryMemberKey.COLOR.name))
        ha_label = CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(CategoryMemberKey.HA_LABEL.name))
        offer_areas = CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(CategoryMemberKey.OFFER_AREAS.name))
        offer_labels = CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(CategoryMemberKey.OFFER_LABELS.name))
        offer_persons = CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(CategoryMemberKey.OFFER_PERSONS.name))
        return ItemCategory(id=id,
                            name=name,
                            icon=icon,
                            parent_id=parent_id,
                            position=position,
                            color=color,
                            ha_label=ha_label,
                            offer_areas=offer_areas,
                            offer_labels=offer_labels,
                            offer_persons=offer_persons)
    # endregion
