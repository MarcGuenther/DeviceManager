"""Schlüssel der Member eines Unterbereichs (Class Scheme.md, 2.5).
Nur DM-Member; ``NAME`` hat Regeln und ändert sich nur über ``ItemSubArea.rename()``.
"""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable


class SubAreaMemberKey:
    """Schlüssel der Member eines Unterbereichs (Class Scheme.md, 2.5)."""

    # member
    # region
    PARENT_ID: Final = MemberKeySettable[str](source=EnumMemberSource.DM, name="parent_id")
    HA_AREA_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="ha_area_id")
    NAME: Final = MemberKey[str](source=EnumMemberSource.DM, name="name")
    ICON: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="icon")
    COLOR: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="color")
    HA_NAME: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="ha_name")
    # endregion
