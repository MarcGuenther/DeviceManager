"""Schlüssel der Member der Einstellungen (Class Scheme.md, 2.2)."""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKeySettable
from .item_settings__enum_subarea_mode import EnumSubareaMode

_DM: Final = EnumMemberSource.DM


class SettingsMemberKey:
    """Je Member eine Konstante; alle ohne Regeln, deshalb ``MemberKeySettable``."""

    SUBAREA_MODE: Final = MemberKeySettable[EnumSubareaMode](source=_DM,
                                                             name="subarea_mode")
    SUBAREA_COLOR: Final = MemberKeySettable[str | None](source=_DM,
                                                         name="subarea_color")
    PERSON_LABELS: Final = MemberKeySettable[bool](source=_DM,
                                                   name="person_labels")
    CATEGORY_LABELS: Final = MemberKeySettable[bool](source=_DM,
                                                     name="category_labels")
    CATEGORY_COLOR: Final = MemberKeySettable[str | None](source=_DM,
                                                          name="category_color")
    SHOW_COUNTS: Final = MemberKeySettable[bool](source=_DM,
                                                 name="show_counts")
