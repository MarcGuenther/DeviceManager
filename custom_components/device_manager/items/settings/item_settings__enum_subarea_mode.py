"""Wie Unterbereiche in HA erscheinen (Class Scheme.md, 2.2)."""

from enum import StrEnum
from typing import Final

from ...framework.converter import ConverterJsonEnum


class EnumSubareaMode(StrEnum):
    """Der Wert ist der String in unserer Datei."""

    PREFIXED = "prefixed"
    """Eigener HA-Bereich, Name mit dem Hauptbereich davor."""
    OWN_NAME = "own_name"
    """Eigener HA-Bereich mit eigenem Namen."""
    LABEL = "label"
    """Gerät im Hauptbereich, Unterbereich als Label."""
    NONE = "none"
    """Gerät im Hauptbereich, Unterbereich nur im Device Manager."""


CONVERTER_JSON_ENUM_SUBAREA_MODE: Final = ConverterJsonEnum(EnumSubareaMode)
