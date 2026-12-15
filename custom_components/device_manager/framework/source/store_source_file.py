"""HAs ``Store`` für unsere Datei, mit Umstellung vom alten Format (Class Scheme.md, 3.9.1).
Erfüllt ``Store`` (Protocol); lädt HA eine Datei mit Version 1, stellt es sie hier um.
Vor der Umwandlung schreibt es die alte Datei einmal unverändert nach
``.storage/device_manager.v1_backup``; zurück geht es nur über diese Kopie.
Nur mit HA prüfbar (Testebene 3); die Umwandlung selbst testet
``MigrationVersion2`` ohne HA.
"""

from typing import Final, override

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from ...const import STORAGE_KEY
from ..converter import JsonValueType
from .migration_version_2 import MigrationVersion2


class StoreSourceFile(Store[dict[str, JsonValueType]]):  # type: ignore[misc]
    """HAs ``Store`` für unsere Datei, mit Umstellung vom alten Format (Class Scheme.md, 3.9.1)."""

    # member
    # region
    _STORAGE_VERSION: Final = 2
    """Version des Dateiformats; Version 1 stellt ``MigrationVersion2`` beim ersten Laden um (3.9.1)."""
    _BACKUP_KEY: Final = f"{STORAGE_KEY}.v1_backup"
    # endregion

    # new
    # region
    def __init__(self, *, hass: HomeAssistant, migration: MigrationVersion2) -> None:
        """``migration`` wandelt den Inhalt einer Datei mit Version 1 um."""
        super().__init__(hass, self._STORAGE_VERSION, STORAGE_KEY)
        self._hass: Final[HomeAssistant] = hass
        self._migration: Final[MigrationVersion2] = migration
    # endregion

    # methods
    # region
    @override
    async def _async_migrate_func(self,
                                  old_major_version: int,
                                  old_minor_version: int,
                                  old_data: dict[str, JsonValueType]) -> dict[str, JsonValueType]:
        """Datei mit Version 1: erst die Kopie schreiben, dann umwandeln; andere Versionen sind unbekannt."""
        if old_major_version != 1:
            raise NotImplementedError(f"Version {old_major_version}.{old_minor_version} unbekannt")
        backup: Store[dict[str, JsonValueType]] = Store(self._hass,
                                                        old_major_version,
                                                        self._BACKUP_KEY,
                                                        minor_version=old_minor_version)
        await backup.async_save(old_data)
        return self._migration.migrate(old_data)
    # endregion
