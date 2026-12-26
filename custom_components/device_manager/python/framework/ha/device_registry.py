"""Was wir von HAs ``DeviceRegistry`` brauchen.
Strukturelles Interface (C#: ``interface IDeviceRegistry``).
HAs ``device_registry.async_get(hass)`` erfüllt es ohne zu erben. Die
``async_``-Methoden sind in HA synchron (``@callback``), nur ohne ``await``
im Event-Loop aufrufbar. Bei ``async_update_device`` ändern sich nur die
übergebenen Werte; ungültige Werte → ``ValueError``. Ausnahmen: ``entry_type`` prüft HA
nicht, und ``via_device_id`` auf ein fehlendes Gerät oder das Gerät selbst wirft
``HomeAssistantError``; beides vor dem Aufruf prüfen.
``disabled_by`` ist in HA ein ``DeviceEntryDisabler``; wir übergeben unser
``EnumDeviceEntryDisabler`` (ein ``StrEnum``, für HA wie Text). Text in HA
getestet (2026-12-14, 0.18.7): angenommen, keine Warnung im Protokoll.
"""

from collections.abc import Iterable
from typing import Protocol

from .device_entry import DeviceEntry
from .enum_device_entry_disabler import EnumDeviceEntryDisabler
from .enum_device_entry_type import EnumDeviceEntryType


class DeviceRegistry(Protocol):
    """Was wir von HAs ``DeviceRegistry`` brauchen."""

    # getter
    # region
    @property
    def devices(self) -> Iterable[DeviceEntry]:
        """Alle Geräte; nur durchlaufen, nicht nachschlagen (in HA als Mapping veraltet, ab 2027.9 weg)."""
    # endregion

    # methods
    # region
    def async_get(self, device_id: str) -> DeviceEntry | None:
        """Gerät oder ``None``."""

    def async_get_or_create(self, *,
                            config_entry_id: str,
                            identifiers: set[tuple[str, str]] | None = None,
                            manufacturer: str | None = ...,
                            model: str | None = ...,
                            name: str | None = ...) -> DeviceEntry:
        """Neues Gerät am Integrationseintrag; HA vergibt die ID."""

    def async_update_device(self,
                            device_id: str,
                            *,
                            area_id: str | None = ...,
                            configuration_url: str | None = ...,
                            disabled_by: EnumDeviceEntryDisabler | None = ...,
                            entry_type: EnumDeviceEntryType | None = ...,
                            hw_version: str | None = ...,
                            labels: set[str] = ...,
                            manufacturer: str | None = ...,
                            model: str | None = ...,
                            model_id: str | None = ...,
                            name: str | None = ...,
                            name_by_user: str | None = ...,
                            serial_number: str | None = ...,
                            sw_version: str | None = ...,
                            via_device_id: str | None = ...) -> DeviceEntry | None:
        """Nur übergebene Werte ändern sich."""

    def async_remove_device(self, device_id: str) -> None:
        """Gerät löschen."""
    # endregion
