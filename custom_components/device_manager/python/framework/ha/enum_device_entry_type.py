"""Art eines Geräts in HA.
Abbild von HAs ``DeviceEntryType``; ein normales Gerät hat dort keinen Wert (``None``).
Bewusste Abweichung: ``UNKNOWN`` gibt es in HA nicht (Tolerant Reader).
HA prüft den Wert beim Schreiben nicht, scheitert aber beim nächsten Laden an
einem unbekannten; ``UNKNOWN`` darf deshalb nie nach HA.
"""

from enum import StrEnum


class EnumDeviceEntryType(StrEnum):
    """Art eines Geräts in HA."""

    # member
    # region
    SERVICE = "service"
    """Ein Dienst, kein Gerät zum Anfassen."""
    UNKNOWN = "unknown"
    """Wert von HA, den dieses Abbild noch nicht kennt (siehe Log)."""
    # endregion
