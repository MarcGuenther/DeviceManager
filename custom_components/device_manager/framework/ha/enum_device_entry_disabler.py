"""Wer ein Gerät in HA deaktiviert hat (Class Scheme.md, 2.1)."""

from enum import StrEnum


class EnumDeviceEntryDisabler(StrEnum):
    """Abbild von HAs ``DeviceEntryDisabler``; HA nimmt den Wert wie Text an."""

    CONFIG_ENTRY = "config_entry"
    """Der Integrationseintrag ist deaktiviert und mit ihm alle seine Geräte."""
    INTEGRATION = "integration"
    """Die Integration hat das Gerät selbst deaktiviert."""
    USER = "user"
    """Ein Nutzer hat das Gerät deaktiviert; welcher, speichert HA nicht."""
