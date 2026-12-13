"""Schlüssel der Member eines Unterbereichs (Class Scheme.md, 2.5)."""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable

_DM: Final = EnumMemberSource.DM


class SubAreaMemberKey:
    """Nur DM-Member; ``NAME`` ändert nur ``ItemSubArea.rename()``."""

    PARENT_ID: Final = MemberKeySettable[str](source=_DM,
                                              name="parent_id")
    HA_AREA_ID: Final = MemberKeySettable[str | None](source=_DM,
                                                      name="ha_area_id")
    NAME: Final = MemberKey[str](source=_DM,
                                 name="name")
    ICON: Final = MemberKeySettable[str | None](source=_DM,
                                                name="icon")
    COLOR: Final = MemberKeySettable[str | None](source=_DM,
                                                 name="color")
    HA_NAME: Final = MemberKeySettable[str | None](source=_DM,
                                                   name="ha_name")
