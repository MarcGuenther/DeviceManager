"""Was wir von HAs ``DeviceEntry`` lesen.
Strukturelles Interface (C#: ``interface IDeviceEntry``), nur lesend.
HAs ``device_registry.DeviceEntry`` erfüllt es; Properties statt Felder,
damit es kovariant bleibt. ``disabled_by`` ist in HA ein eigenes ``StrEnum``; der SaveLoadAdapter
übersetzt es in ``EnumDeviceEntryDisabler``, ebenso ``entry_type`` in ``EnumDeviceEntryType``.
"""

from collections.abc import Set
from typing import Protocol


class DeviceEntry(Protocol):
    """Was wir von HAs ``DeviceEntry`` lesen."""

    # getter
    # region
    @property
    def id(self) -> str:
        """Feste ID des Geräts in HA."""

    @property
    def name(self) -> str | None:
        """Name der Integration."""

    @property
    def name_by_user(self) -> str | None:
        """Vom Nutzer vergebener Name."""

    @property
    def area_id(self) -> str | None:
        """Bereich in HA."""

    @property
    def via_device_id(self) -> str | None:
        """„Verbunden über“ ein anderes Gerät."""

    @property
    def entry_type(self) -> str | None:
        """Art des Geräts; ``None`` = normales Gerät."""

    @property
    def configuration_url(self) -> str | None:
        """Link zur Konfiguration."""

    @property
    def labels(self) -> Set[str]:
        """IDs der Labels."""

    @property
    def disabled_by(self) -> str | None:
        """Wer deaktiviert hat; ``None`` = aktiv."""

    @property
    def config_entry_id(self) -> str | None:
        """ID des Integrationseintrags (``primary_config_entry`` ist in HA veraltet, ab 2027.10 weg)."""

    @property
    def manufacturer(self) -> str | None:
        """Hersteller."""

    @property
    def model(self) -> str | None:
        """Modell."""

    @property
    def model_id(self) -> str | None:
        """Modellnummer."""

    @property
    def sw_version(self) -> str | None:
        """Softwareversion."""

    @property
    def hw_version(self) -> str | None:
        """Hardwareversion."""

    @property
    def serial_number(self) -> str | None:
        """Seriennummer."""
    # endregion
