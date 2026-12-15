"""Wie Unterbereiche in HA erscheinen (Class Scheme.md, 2.2).
Der Wert ist der String in unserer Datei.
"""

from enum import StrEnum
from typing import Final

from ...framework.converter import ConverterJsonEnum


class EnumSubareaMode(StrEnum):
    """Wie Unterbereiche in HA erscheinen (Class Scheme.md, 2.2)."""

    # member
    # region
    PREFIXED = "prefixed"
    """Eigener HA-Bereich, Name mit dem Hauptbereich davor."""
    OWN_NAME = "own_name"
    """Eigener HA-Bereich mit eigenem Namen."""
    LABEL = "label"
    """Gerät im Hauptbereich, Unterbereich als Label."""
    NONE = "none"
    """Gerät im Hauptbereich, Unterbereich nur im Device Manager."""
    # endregion


CONVERTER_JSON_ENUM_SUBAREA_MODE: Final = ConverterJsonEnum(EnumSubareaMode)
