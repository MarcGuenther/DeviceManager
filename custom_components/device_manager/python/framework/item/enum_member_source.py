"""Quelle eines Members.
Woher ein Member stammt und wohin der SaveLoadAdapter ihn schreibt.
- ``HA``: Home-Assistant-Registry, echte Typen, kein Converter
- ``DM``: unsere Datei, über den Converter des Members
- ``INFO``: Wert ist eine ``Info``; was wohin geht, bestimmt der Info-Typ
"""

from enum import Enum


class EnumMemberSource(Enum):
    """Quelle eines Members."""

    # member
    # region
    HA = "ha"
    DM = "dm"
    INFO = "info"
    # endregion
