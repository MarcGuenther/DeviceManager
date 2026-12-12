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

DEFAULT_ICON: Final = "mdi:devices"

_SECTION: Final = EnumSourceFileSection.CATEGORIES
_KEY: Final = CategoryMemberKey


class SaveLoadAdapterCategory(SaveLoadAdapter[ItemCategory]):
    """Einzige Quelle: Abschnitt ``categories`` in ``SourceFile``.

    Fehlende Schlüssel mit Standardwert ``None`` (``parent_id``, ``color``,
    ``ha_label``, ``offer_…``) gelten als ``None``; ``name``, ``icon`` und
    ``position`` sind Pflicht, sonst ``ErrorSource("data_invalid")``.
    """

    def __init__(self, *,
                 source_file: SourceFile) -> None:
        self._source_file: Final[SourceFile] = source_file

    @override
    def exists(self, id: str) -> bool:
        return self._source_file.entry(_SECTION, id) is not None

    def load_children(self, parent_id: str | None) -> list[ItemCategory]:
        """Geschwister unter ``parent_id`` (``None`` = Hauptkategorien), sortiert nach ``position``."""
        children = [category for category in self.load_all()
                    if category.get(_KEY.PARENT_ID) == parent_id]
        return sorted(children,
                      key=lambda category: (category.get(_KEY.POSITION), category.id))

    def load_ancestors(self, category_id: str) -> tuple[ItemCategory, ...]:
        """Elternteil zuerst, Hauptkategorie zuletzt; ohne die Kategorie selbst.

        Ein unbekannter Elternteil beendet die Kette (die Kategorie gilt dann
        als Hauptkategorie, 2.4.1). Kreise verhindert ``ServiceCategory``; die
        Sperre ``seen`` schützt nur vor einer beschädigten Datei.
        """
        ancestors: list[ItemCategory] = []
        seen = {category_id}
        parent_id = self.load(category_id).get(_KEY.PARENT_ID)
        while parent_id is not None and parent_id not in seen and self.exists(parent_id):
            parent = self.load(parent_id)
            ancestors.append(parent)
            seen.add(parent_id)
            parent_id = parent.get(_KEY.PARENT_ID)
        return tuple(ancestors)

    def create(self, *,
               name: str,
               icon: str | None,
               parent_id: str | None,
               position: int) -> ItemCategory:
        """Neue Kategorie mit eigener ID; Name nach den Regeln von ``rename()``, ohne Icon ``DEFAULT_ICON``."""
        category = ItemCategory(id=uuid4().hex,
                                name=name,
                                icon=icon or DEFAULT_ICON,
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
            _KEY.NAME.name: CONVERTER_JSON_STR.to_json(category.get(_KEY.NAME)),
            _KEY.ICON.name: CONVERTER_JSON_STR.to_json(category.get(_KEY.ICON)),
            _KEY.POSITION.name: CONVERTER_JSON_INT.to_json(position)}
        if parent_id is not None:
            values[_KEY.PARENT_ID.name] = CONVERTER_JSON_STR_NULLABLE.to_json(parent_id)
        self._source_file.set_values(_SECTION,
                                     category.id,
                                     values)
        return category

    def remove(self, category: ItemCategory) -> None:
        """Eintrag löschen; Geschwister und Geräte ordnet ``ServiceCategory``."""
        self._source_file.remove_entry(_SECTION,
                                       category.id)

    @override
    def _read(self, id: str) -> ItemCategory:
        entry = self._source_file.entry(_SECTION, id)
        if entry is None:
            raise ErrorNotFound(code="not_found",
                                message=f"Kategorie {id} gibt es nicht")
        return self._from_entry(id,
                                entry)

    @override
    def _read_all(self) -> list[ItemCategory]:
        return [self._from_entry(id, entry)
                for id, entry in self._source_file.section(_SECTION).items()]

    @override
    def _write(self, item: ItemCategory) -> None:
        values = item.changes_json(EnumMemberSource.DM)
        if values:
            self._source_file.set_values(_SECTION,
                                         item.id,
                                         values)

    @staticmethod
    def _from_entry(id: str,
                    entry: dict[str, JsonValueType]) -> ItemCategory:
        """Pflichtschlüssel fehlen → ``TypeError`` (``entry.get`` liefert ``None``)."""
        return ItemCategory(id=id,
                            name=CONVERTER_JSON_STR.from_json(entry.get(_KEY.NAME.name)),
                            icon=CONVERTER_JSON_STR.from_json(entry.get(_KEY.ICON.name)),
                            parent_id=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.PARENT_ID.name)),
                            position=CONVERTER_JSON_INT.from_json(entry.get(_KEY.POSITION.name)),
                            color=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.COLOR.name)),
                            ha_label=CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(_KEY.HA_LABEL.name)),
                            offer_areas=CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(_KEY.OFFER_AREAS.name)),
                            offer_labels=CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(_KEY.OFFER_LABELS.name)),
                            offer_persons=CONVERTER_JSON_BOOL_NULLABLE.from_json(entry.get(_KEY.OFFER_PERSONS.name)))
