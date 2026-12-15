"""Wer eine Entität in HA deaktiviert hat (Class Scheme.md, 2.3).
Abbild von HAs ``RegistryEntryDisabler`` (Entitäten); HA nimmt den Wert wie Text an.
Bewusste Abweichung: ``UNKNOWN`` gibt es in HA nicht (Tolerant Reader).
"""

from enum import StrEnum


class EnumRegistryEntryDisabler(StrEnum):
    """Wer eine Entität in HA deaktiviert hat (Class Scheme.md, 2.3)."""

    # member
    # region
    CONFIG_ENTRY = "config_entry"
    """Der Integrationseintrag ist deaktiviert und mit ihm alle seine Entitäten."""
    DEVICE = "device"
    """Das Gerät der Entität ist deaktiviert."""
    HASS = "hass"
    """HA selbst hat die Entität deaktiviert."""
    INTEGRATION = "integration"
    """Die Integration hat die Entität selbst deaktiviert."""
    USER = "user"
    """Ein Nutzer hat die Entität deaktiviert; welcher, speichert HA nicht."""
    UNKNOWN = "unknown"
    """Wert von HA, den dieses Abbild noch nicht kennt; deaktiviert, Grund unbekannt (siehe Log)."""
    # endregion
