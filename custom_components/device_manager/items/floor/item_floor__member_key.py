"""Schlüssel der Member einer Etage (Class Scheme.md, 2.6)."""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable

_HA: Final = EnumMemberSource.HA


class FloorMemberKey:
    """Nur HA-Member; ``NAME`` ändert nur ``ItemFloor.rename()``."""

    NAME: Final = MemberKey[str](source=_HA,
                                 name="name")
    ICON: Final = MemberKeySettable[str | None](source=_HA,
                                                name="icon")
    LEVEL: Final = MemberKeySettable[int | None](source=_HA,
                                                 name="level")
