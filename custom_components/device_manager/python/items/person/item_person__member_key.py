"""Schlüssel der Member einer Person (Class Scheme.md, 2.7).
HA-Member nur lesbar (``MemberKey``), DM-Member frei setzbar.
"""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable


class PersonMemberKey:
    """Schlüssel der Member einer Person (Class Scheme.md, 2.7)."""

    # member
    # region
    NAME: Final = MemberKey[str](source=EnumMemberSource.HA, name="name")
    PICTURE: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="picture")
    ICON: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="icon")
    COLOR: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="color")
    OWN_ICON: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="own_icon")
    # endregion
