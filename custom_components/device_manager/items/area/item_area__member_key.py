"""Schlüssel der Member eines Bereichs (Class Scheme.md, 2.5)."""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable

_HA: Final = EnumMemberSource.HA


class AreaMemberKey:
    """Nur HA-Member; ``NAME`` ändert nur ``ItemArea.rename()``."""

    NAME: Final = MemberKey[str](source=_HA,
                                 name="name")
    ICON: Final = MemberKeySettable[str | None](source=_HA,
                                                name="icon")
    FLOOR_ID: Final = MemberKeySettable[str | None](source=_HA,
                                                    name="floor_id")
