"""Lädt und speichert die Einstellungen in unserer Datei (Class Scheme.md, 2.2, 3.1).
Einzige Quelle: Eintrag ``main`` im Abschnitt ``settings``.
Den Eintrag gibt es immer: Fehlt er oder ein Schlüssel, gilt der
Standardwert (in der Datei stehen nur Abweichungen, 3.9).
"""

from typing import Final, override

from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorNotFound
from ...framework.item import EnumMemberSource
from ...framework.save_load_adapter import SaveLoadAdapter
from ...framework.source import EnumSourceFileSection, SourceFile
from .item_settings import ItemSettings
from .item_settings__enum_subarea_mode import CONVERTER_JSON_ENUM_SUBAREA_MODE, EnumSubareaMode
from .item_settings__member_key import SettingsMemberKey


class SaveLoadAdapterSettings(SaveLoadAdapter[ItemSettings]):
    """Lädt und speichert die Einstellungen in unserer Datei (Class Scheme.md, 2.2, 3.1)."""

    # member
    # region
    _SECTION: Final = EnumSourceFileSection.SETTINGS
    _MAIN_ID: Final = "main"
    """ID des einzigen Eintrags."""
    # endregion

    # new
    # region
    def __init__(self, *, source_file: SourceFile) -> None:
        """``source_file`` ist die einzige Quelle, darin der Abschnitt ``settings``."""
        self._source_file: Final[SourceFile] = source_file
    # endregion

    # methods
    # region
    @override
    def exists(self, id: str) -> bool:
        return id == self._MAIN_ID

    def load_main(self) -> ItemSettings:
        """Die Einstellungen, ohne ID, weil es nur diesen einen Eintrag gibt."""
        return self.load(self._MAIN_ID)

    @override
    def _read(self, id: str) -> ItemSettings:
        if id != self._MAIN_ID:
            raise ErrorNotFound(code="not_found", message=f"Einstellungen {id} gibt es nicht")
        entry = self._source_file.entry(self._SECTION, id) or {}
        subarea_mode = CONVERTER_JSON_ENUM_SUBAREA_MODE.from_json(entry.get(SettingsMemberKey.SUBAREA_MODE.name,
                                                                            EnumSubareaMode.PREFIXED.value))
        subarea_color = CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(SettingsMemberKey.SUBAREA_COLOR.name))
        person_labels = CONVERTER_JSON_BOOL.from_json(entry.get(SettingsMemberKey.PERSON_LABELS.name, True))
        category_labels = CONVERTER_JSON_BOOL.from_json(entry.get(SettingsMemberKey.CATEGORY_LABELS.name, False))
        category_color = CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(SettingsMemberKey.CATEGORY_COLOR.name))
        show_counts = CONVERTER_JSON_BOOL.from_json(entry.get(SettingsMemberKey.SHOW_COUNTS.name, True))
        return ItemSettings(id=id,
                            subarea_mode=subarea_mode,
                            subarea_color=subarea_color,
                            person_labels=person_labels,
                            category_labels=category_labels,
                            category_color=category_color,
                            show_counts=show_counts)

    @override
    def _read_all(self) -> list[ItemSettings]:
        return [self._read(self._MAIN_ID)]

    @override
    def _write(self, item: ItemSettings) -> None:
        values: dict[str, JsonValueType] = item.changes_json(EnumMemberSource.DM)
        if values:
            self._source_file.set_values(self._SECTION, item.id, values)
    # endregion
