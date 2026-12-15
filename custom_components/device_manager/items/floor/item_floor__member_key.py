"""Schlüssel der Member einer Etage (Class Scheme.md, 2.6).
Nur HA-Member; ``NAME`` hat Regeln und ändert sich nur über ``ItemFloor.rename()``.
"""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable


class FloorMemberKey:
    """Schlüssel der Member einer Etage (Class Scheme.md, 2.6)."""

    # member
    # region
    NAME: Final = MemberKey[str](source=EnumMemberSource.HA, name="name")
    ICON: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="icon")
    LEVEL: Final = MemberKeySettable[int | None](source=EnumMemberSource.HA, name="level")
    # endregion
