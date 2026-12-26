"""Schlüssel der Member eines Geräts.
Geordnet nach Quelle: HA, DM, Info; Member mit Regeln haben ``MemberKey``.
"""

from typing import Final

from ...framework.ha import EnumDeviceEntryDisabler, EnumDeviceEntryType
from ...framework.item import EnumMemberSource, ItemDeletable, MemberKey, MemberKeySettable
from ..info.info import Info


class DeviceMemberKey:
    """Schlüssel der Member eines Geräts."""

    # member
    # region
    NAME: Final = MemberKey[str](source=EnumMemberSource.HA, name="name")
    NAME_BY_USER: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="name_by_user")
    AREA_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="area_id")
    VIA_DEVICE_ID: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="via_device_id")
    ENTRY_TYPE: Final = MemberKey[EnumDeviceEntryType | None](source=EnumMemberSource.HA, name="entry_type")
    LABEL_IDS: Final = MemberKey[frozenset[str]](source=EnumMemberSource.HA, name="label_ids")
    DISABLED_BY: Final = MemberKey[EnumDeviceEntryDisabler | None](source=EnumMemberSource.HA, name="disabled_by")
    INTEGRATION_ID: Final = MemberKey[str | None](source=EnumMemberSource.HA, name="integration_id")
    CATEGORY_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="category_id")
    MERGED_INTO_ID: Final = MemberKey[str | None](source=EnumMemberSource.DM, name="merged_into_id")
    PERSON_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="person_id")
    SUB_AREA_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="sub_area_id")
    DELETED_AT: Final = ItemDeletable.DELETED_AT
    DESCRIPTION: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="description")
    MANUFACTURER: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="manufacturer")
    MODEL: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="model")
    MODEL_ID: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="model_id")
    SW_VERSION: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="sw_version")
    HW_VERSION: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="hw_version")
    SERIAL_NUMBER: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="serial_number")
    CONFIGURATION_URL: Final = MemberKey[Info](source=EnumMemberSource.INFO, name="configuration_url")
    INFOS: Final = (MANUFACTURER,
                    MODEL,
                    MODEL_ID,
                    SW_VERSION,
                    HW_VERSION,
                    SERIAL_NUMBER,
                    CONFIGURATION_URL)
    # endregion
