"""Schlüssel der Member eines Bereichs (Class Scheme.md, 2.5).
Nur HA-Member; ``NAME`` hat Regeln und ändert sich nur über ``ItemArea.rename()``.
"""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable


class AreaMemberKey:
    """Schlüssel der Member eines Bereichs (Class Scheme.md, 2.5)."""

    # member
    # region
    NAME: Final = MemberKey[str](source=EnumMemberSource.HA, name="name")
    ICON: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="icon")
    FLOOR_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="floor_id")
    # endregion
