"""Schlüssel der Member einer Entität (Class Scheme.md, 2.3)."""

from datetime import datetime
from typing import Final

from ...framework.ha import EnumRegistryEntryDisabler
from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable
from ..info.info import Info

_HA: Final = EnumMemberSource.HA
_DM: Final = EnumMemberSource.DM
_INFO: Final = EnumMemberSource.INFO


class EntityMemberKey:
    """Geordnet nach Quelle: HA, DM, Info; Member mit Regeln haben ``MemberKey``."""

    ENTITY_ID: Final = MemberKey[str](source=_HA,
                                      name="entity_id")
    NAME: Final = MemberKey[str | None](source=_HA,
                                        name="name")
    ORIGINAL_NAME: Final = MemberKey[str | None](source=_HA,
                                                 name="original_name")
    ICON: Final = MemberKey[str | None](source=_HA,
                                        name="icon")
    ORIGINAL_ICON: Final = MemberKey[str | None](source=_HA,
                                                 name="original_icon")
    LABEL_IDS: Final = MemberKey[frozenset[str]](source=_HA,
                                                 name="label_ids")
    DISABLED_BY: Final = MemberKey[EnumRegistryEntryDisabler | None](source=_HA,
                                                                     name="disabled_by")
    HIDDEN_BY: Final = MemberKey[str | None](source=_HA,
                                             name="hidden_by")

    DEVICE_PINNED: Final = MemberKeySettable[bool](source=_DM,
                                                   name="device_pinned")
    DELETED_AT: Final = MemberKey[datetime | None](source=_DM,
                                                   name="deleted_at")

    DEVICE_ID: Final = MemberKey[Info](source=_INFO,
                                       name="device_id")
    ENTITY_CATEGORY: Final = MemberKey[Info](source=_INFO,
                                             name="entity_category")

    INFOS: Final = (DEVICE_ID,
                    ENTITY_CATEGORY)
