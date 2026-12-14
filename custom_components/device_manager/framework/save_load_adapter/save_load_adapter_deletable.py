"""SaveLoadAdapter für Items aus HA, deren Daten das Löschen in HA überleben (Class Scheme.md, 3.1)."""

from abc import abstractmethod
from typing import Final, override

from ..converter import JsonValueType
from ..error import ErrorNotFound
from ..item import ItemDeletable
from ..source import EnumSourceFileSection, SourceFile
from .save_load_adapter import SaveLoadAdapter


class SaveLoadAdapterDeletable[T: ItemDeletable, E](SaveLoadAdapter[T]):
    """SaveLoadAdapter für Items aus HA, deren Daten das Löschen in HA überleben (Class Scheme.md, 3.1)."""

    # new
    # region
    def __init__(self, *,
                 source_file: SourceFile,
                 section: EnumSourceFileSection) -> None:
        """Quellen: HA-Registry der Ableitung (Typ ``E`` = HA-Eintrag) und unser Abschnitt ``section``."""
        self._source_file: Final = source_file
        self._section: Final = section
    # endregion

    # methods
    # region
    @override
    def exists(self, id: str) -> bool:
        """Steht in HA oder in unserer Datei (in HA gelöscht, Daten aufbewahrt)."""
        return self._ha_entry(id) is not None or self._source_file.entry(self._section, id) is not None

    def discard(self, item: T) -> None:
        """Unseren Eintrag endgültig entfernen; in HA ist das Item schon weg."""
        self._source_file.remove_entry(self._section, item.id)

    @abstractmethod
    def apply_overridden(self, item: T) -> bool:
        """Soll gegen Ist (3.14.3); ``True``, wenn etwas nach HA geschrieben wurde."""

    @override
    def _read(self, id: str) -> T:
        """HA-Eintrag und unser Eintrag; fehlen beide, ``ErrorNotFound``."""
        entry = self._ha_entry(id)
        data = self._source_file.entry(self._section, id)
        if entry is None and data is None:
            raise ErrorNotFound(code="not_found", message=f"{self._item_name} {id} gibt es nicht")
        return self._from_sources(id, entry, data)

    @override
    def _read_all(self) -> list[T]:
        """Alle aus HA, dazu die nur noch in unserer Datei (in HA gelöscht)."""
        entries = self._ha_entries()
        section = self._source_file.section(self._section)
        items = [self._from_sources(id, entry, section.get(id)) for id, entry in entries.items()]
        items += [self._from_sources(id, None, data) for id, data in section.items() if id not in entries]
        return items

    @abstractmethod
    def _ha_entry(self, id: str) -> E | None:
        """HA-Eintrag zur ID oder ``None``."""

    @abstractmethod
    def _ha_entries(self) -> dict[str, E]:
        """Alle HA-Einträge nach ID, in der Reihenfolge von HA."""

    @abstractmethod
    def _from_sources(self, id: str, entry: E | None, data: dict[str, JsonValueType] | None) -> T:
        """Item aus HA-Eintrag und unserem Eintrag (beide dürfen fehlen, nicht zugleich)."""
    # endregion
