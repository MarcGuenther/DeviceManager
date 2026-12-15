"""Schlüssel der Member der Einstellungen (Class Scheme.md, 2.2).
Alle ohne Regeln, deshalb ``MemberKeySettable``.
"""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKeySettable
from .item_settings__enum_subarea_mode import EnumSubareaMode


class SettingsMemberKey:
    """Schlüssel der Member der Einstellungen (Class Scheme.md, 2.2)."""

    # member
    # region
    SUBAREA_MODE: Final = MemberKeySettable[EnumSubareaMode](source=EnumMemberSource.DM, name="subarea_mode")
    SUBAREA_COLOR: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="subarea_color")
    PERSON_LABELS: Final = MemberKeySettable[bool](source=EnumMemberSource.DM, name="person_labels")
    CATEGORY_LABELS: Final = MemberKeySettable[bool](source=EnumMemberSource.DM, name="category_labels")
    CATEGORY_COLOR: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="category_color")
    SHOW_COUNTS: Final = MemberKeySettable[bool](source=EnumMemberSource.DM, name="show_counts")
    # endregion
