"""Quelle eines Members (Class Scheme.md, 3.4)."""

from enum import Enum


class EnumMemberSource(Enum):
    """Woher ein Member stammt und wohin der SaveLoadAdapter ihn schreibt.

    - ``HA``: Home-Assistant-Registry, echte Typen, kein Converter
    - ``DM``: unsere Datei, über den Converter des Members
    - ``INFO``: Wert ist eine ``Info``; was wohin geht, bestimmt der Info-Typ
    """

    HA = "ha"
    DM = "dm"
    INFO = "info"
