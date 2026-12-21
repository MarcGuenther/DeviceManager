"""Wer ein Gerät in HA deaktiviert hat (Class Scheme.md, 2.1).
Abbild von HAs ``DeviceEntryDisabler``; HA nimmt den Wert wie Text an.
Bewusste Abweichung: ``UNKNOWN`` gibt es in HA nicht (Tolerant Reader).
"""

from enum import StrEnum


class EnumDeviceEntryDisabler(StrEnum):
    """Wer ein Gerät in HA deaktiviert hat (Class Scheme.md, 2.1)."""

    # member
    # region
    CONFIG_ENTRY = "config_entry"
    """Der Integrationseintrag ist deaktiviert und mit ihm alle seine Geräte."""
    INTEGRATION = "integration"
    """Die Integration hat das Gerät selbst deaktiviert."""
    USER = "user"
    """Ein Nutzer hat das Gerät deaktiviert; welcher, speichert HA nicht."""
    UNKNOWN = "unknown"
    """Wert von HA, den dieses Abbild noch nicht kennt; deaktiviert, Grund unbekannt (siehe Log)."""
    # endregion
