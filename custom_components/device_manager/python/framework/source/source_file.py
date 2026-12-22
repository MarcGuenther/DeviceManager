"""Unsere Datei im Arbeitsspeicher.
Hält die ganze Datei: Abschnitt → ID → Eintrag (nur JSON, keine Items),
weil HAs ``Store`` sie nur als Ganzes liest und schreibt.
Die Wahrheit liegt im Arbeitsspeicher, jede Änderung gilt sofort;
auf die Platte schreibt ``_store`` verzögert von selbst.
C#: ``Dictionary<Section, Dictionary<string, Dictionary<string, JsonNode?>>>``.
"""

import copy
from typing import Final

from ..converter import JsonValueType
from .enum_source_file_section import EnumSourceFileSection
from .store import Store

type Entries = dict[str, dict[str, JsonValueType]]


class SourceFile:
    """Unsere Datei im Arbeitsspeicher."""

    # member
    # region
    _SAVE_DELAY: Final = 10.0
    """So viele Sekunden nach der letzten Änderung wird geschrieben, wie bei HAs Registries.
    Beim Herunterfahren schreibt HA selbst; nur ein harter Absturz verliert die letzten Änderungen.
    """
    # endregion

    # new
    # region
    def __init__(self, *, store: Store) -> None:
        """``store`` liest und schreibt die Datei; bis ``load()`` sind alle Abschnitte leer."""
        self._store: Final[Store] = store
        self._data: Final[dict[EnumSourceFileSection, Entries]] = {section: {} for section in EnumSourceFileSection}
    # endregion

    # methods
    # region
    def entry(self, section: EnumSourceFileSection, id: str) -> dict[str, JsonValueType] | None:
        """Kopie des Eintrags; ``None``, wenn das Item nur Standardwerte hat.
        Eine Kopie, damit niemand an ``set_values()`` vorbei ändert.
        """
        entry = self._data[section].get(id)
        return None if entry is None else copy.deepcopy(entry)

    def section(self, section: EnumSourceFileSection) -> Entries:
        """Kopie aller Einträge des Abschnitts."""
        return copy.deepcopy(self._data[section])

    def set_values(self, section: EnumSourceFileSection, id: str, values: dict[str, JsonValueType]) -> None:
        """Nur die übergebenen Schlüssel ersetzen, alle anderen bleiben.
        So löscht ein vergessener Member nicht still seinen gespeicherten Wert.
        """
        self._data[section].setdefault(id, {}).update(copy.deepcopy(values))
        self._schedule_save()

    def remove_values(self, section: EnumSourceFileSection, id: str, keys: list[str]) -> None:
        """Nur diese Schlüssel aus dem Eintrag entfernen; fehlende übergehen."""
        entry = self._data[section].get(id, {})
        present = [key for key in keys if key in entry]
        for key in present:
            del entry[key]
        if present:
            self._schedule_save()

    def remove_entry(self, section: EnumSourceFileSection, id: str) -> None:
        """Eintrag löschen; fehlt er, passiert nichts."""
        if self._data[section].pop(id, None) is not None:
            self._schedule_save()

    async def load(self) -> None:
        """Ganze Datei lesen; fehlt sie, bleiben alle Abschnitte leer.
        Wirft ``TypeError``, wenn ein Abschnitt kein Objekt aus Objekten ist.
        """
        data = await self._store.async_load()
        for section in EnumSourceFileSection:
            self._data[section] = self._entries_from_json(section, (data or {}).get(section.value, {}))

    async def flush(self) -> None:
        """Sofort schreiben, ohne die Verzögerung abzuwarten."""
        await self._store.async_save(self._to_json())

    def _schedule_save(self) -> None:
        self._store.async_delay_save(self._to_json, self._SAVE_DELAY)

    def _to_json(self) -> dict[str, JsonValueType]:
        return {section.value: dict(entries) for section, entries in self._data.items()}

    @staticmethod
    def _entries_from_json(section: EnumSourceFileSection, data: JsonValueType) -> Entries:
        if not isinstance(data, dict):
            raise TypeError(f"Abschnitt {section.value}: Objekt erwartet")
        entries: Entries = {}
        for id, entry in data.items():
            if not isinstance(entry, dict):
                raise TypeError(f"Abschnitt {section.value}, Eintrag {id}: Objekt erwartet")
            entries[id] = entry
        return entries
    # endregion
