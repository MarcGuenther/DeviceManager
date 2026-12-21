"""Schlüssel der Member eines Labels (Class Scheme.md, 2.8).
``NAME`` ändert nur ``ItemLabel.rename()``, die DM-Member nur ``manage()`` und ``release()``.
"""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable
from .item_label__enum_managed_label_kind import EnumManagedLabelKind


class LabelMemberKey:
    """Schlüssel der Member eines Labels (Class Scheme.md, 2.8)."""

    # member
    # region
    NAME: Final = MemberKey[str](source=EnumMemberSource.HA, name="name")
    ICON: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="icon")
    COLOR: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="color")
    DESCRIPTION: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="description")
    MANAGED_KIND: Final = MemberKey[EnumManagedLabelKind | None](source=EnumMemberSource.DM, name="managed_kind")
    MANAGED_TARGET_ID: Final = MemberKey[str | None](source=EnumMemberSource.DM, name="managed_target_id")
    CREATED: Final = MemberKey[bool](source=EnumMemberSource.DM, name="created")
    # endregion
