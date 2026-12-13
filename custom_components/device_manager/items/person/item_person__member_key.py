"""Schlüssel der Member einer Person (Class Scheme.md, 2.7)."""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable

_HA: Final = EnumMemberSource.HA
_DM: Final = EnumMemberSource.DM


class PersonMemberKey:
    """HA-Member nur lesbar (``MemberKey``), DM-Member frei setzbar."""

    NAME: Final = MemberKey[str](source=_HA,
                                 name="name")
    PICTURE: Final = MemberKey[str | None](source=_HA,
                                           name="picture")
    ICON: Final = MemberKey[str | None](source=_HA,
                                        name="icon")
    COLOR: Final = MemberKeySettable[str | None](source=_DM,
                                                 name="color")
    OWN_ICON: Final = MemberKeySettable[str | None](source=_DM,
                                                    name="own_icon")
