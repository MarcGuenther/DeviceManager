"""Schlüssel der Member eines Labels (Class Scheme.md, 2.8)."""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable
from .item_label__enum_managed_label_kind import EnumManagedLabelKind

_HA: Final = EnumMemberSource.HA
_DM: Final = EnumMemberSource.DM


class LabelMemberKey:
    """``NAME`` ändert nur ``rename()``, die DM-Member nur ``manage()``/``release()``."""

    NAME: Final = MemberKey[str](source=_HA,
                                 name="name")
    ICON: Final = MemberKeySettable[str | None](source=_HA,
                                                name="icon")
    COLOR: Final = MemberKeySettable[str | None](source=_HA,
                                                 name="color")
    DESCRIPTION: Final = MemberKeySettable[str | None](source=_HA,
                                                       name="description")
    MANAGED_KIND: Final = MemberKey[EnumManagedLabelKind | None](source=_DM,
                                                                 name="managed_kind")
    MANAGED_TARGET_ID: Final = MemberKey[str | None](source=_DM,
                                                     name="managed_target_id")
    CREATED: Final = MemberKey[bool](source=_DM,
                                     name="created")
