"""Schlüssel der Member eines Geräts (Class Scheme.md, 2.1)."""

from datetime import datetime
from typing import Final

from ...framework.ha import EnumDeviceEntryDisabler
from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable
from ..info.info import Info

_HA: Final = EnumMemberSource.HA
_DM: Final = EnumMemberSource.DM
_INFO: Final = EnumMemberSource.INFO


class DeviceMemberKey:
    """Geordnet nach Quelle: HA, DM, Info; Member mit Regeln haben ``MemberKey``."""

    NAME: Final = MemberKey[str](source=_HA,
                                 name="name")
    NAME_BY_USER: Final = MemberKey[str | None](source=_HA,
                                                name="name_by_user")
    AREA_ID: Final = MemberKeySettable[str | None](source=_HA,
                                                   name="area_id")
    VIA_DEVICE_ID: Final = MemberKey[str | None](source=_HA,
                                                 name="via_device_id")
    CONFIGURATION_URL: Final = MemberKey[str | None](source=_HA,
                                                     name="configuration_url")
    LABEL_IDS: Final = MemberKey[frozenset[str]](source=_HA,
                                                 name="label_ids")
    DISABLED_BY: Final = MemberKey[EnumDeviceEntryDisabler | None](source=_HA,
                                                                   name="disabled_by")
    INTEGRATION_ID: Final = MemberKey[str | None](source=_HA,
                                                  name="integration_id")

    CATEGORY_ID: Final = MemberKeySettable[str | None](source=_DM,
                                                       name="category_id")
    MERGED_INTO_ID: Final = MemberKey[str | None](source=_DM,
                                                  name="merged_into_id")
    PERSON_ID: Final = MemberKeySettable[str | None](source=_DM,
                                                     name="person_id")
    SUB_AREA_ID: Final = MemberKeySettable[str | None](source=_DM,
                                                       name="sub_area_id")
    DELETED_AT: Final = MemberKey[datetime | None](source=_DM,
                                                   name="deleted_at")
    DESCRIPTION: Final = MemberKeySettable[str | None](source=_DM,
                                                       name="description")

    MANUFACTURER: Final = MemberKey[Info](source=_INFO,
                                          name="manufacturer")
    MODEL: Final = MemberKey[Info](source=_INFO,
                                   name="model")
    MODEL_ID: Final = MemberKey[Info](source=_INFO,
                                      name="model_id")
    SW_VERSION: Final = MemberKey[Info](source=_INFO,
                                        name="sw_version")
    HW_VERSION: Final = MemberKey[Info](source=_INFO,
                                        name="hw_version")
    SERIAL_NUMBER: Final = MemberKey[Info](source=_INFO,
                                           name="serial_number")

    INFOS: Final = (MANUFACTURER,
                    MODEL,
                    MODEL_ID,
                    SW_VERSION,
                    HW_VERSION,
                    SERIAL_NUMBER)
