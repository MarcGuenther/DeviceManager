"""Schlüssel der Member einer Entität (Class Scheme.md, 2.3).
Geordnet nach Quelle: HA, DM, Info; Member mit Regeln haben ``MemberKey``.
"""

from typing import Final

from ...framework.ha import EnumRegistryEntryDisabler
from ...framework.item import EnumMemberSource, ItemDeletable, MemberKey, MemberKeySettable
from ..info.info import Info


class EntityMemberKey:
    """Schlüssel der Member einer Entität (Class Scheme.md, 2.3)."""

    # member
    # region
    ENTITY_ID: Final = MemberKey[str](source=EnumMemberSource.HA, name="entity_id")
    NAME: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="name")
    ORIGINAL_NAME: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="original_name")
    ICON: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="icon")
    ORIGINAL_ICON: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="original_icon")
    LABEL_IDS: Final = MemberKey[frozenset[str]](source=EnumMemberSource.HA, name="label_ids")
    DISABLED_BY: Final = MemberKey[EnumRegistryEntryDisabler | None](source=EnumMemberSource.HA, name="disabled_by")
    HIDDEN_BY: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="hidden_by")
    DEVICE_PINNED: Final = MemberKeySettable[bool](source=EnumMemberSource.DM, name="device_pinned")
    DELETED_AT: Final = ItemDeletable.DELETED_AT
    DEVICE_ID: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="device_id")
    ENTITY_CATEGORY: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="entity_category")
    INFOS: Final = (DEVICE_ID,
                    ENTITY_CATEGORY)
    # endregion
