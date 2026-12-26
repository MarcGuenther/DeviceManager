"""Tests für ItemDevice."""

from datetime import UTC, datetime

import pytest

from custom_components.device_manager.python.framework.error import ErrorRule
from custom_components.device_manager.python.framework.ha import EnumDeviceEntryDisabler, EnumDeviceEntryType
from custom_components.device_manager.python.framework.item import EnumMemberSource, MemberKey
from custom_components.device_manager.python.items.device import DeviceMemberKey, ItemDevice
from custom_components.device_manager.python.items.info import Info, InfoIntegration, InfoOverridden, InfoOwn

KEY = DeviceMemberKey
NOW = datetime(2026, 12, 13, 12, 0, tzinfo=UTC)


def _device(*,
            integration_id: str | None = "hue",
            name_by_user: str | None = None,
            area_id: str | None = "kueche",
            label_ids: frozenset[str] = frozenset({"a"}),
            disabled_by: EnumDeviceEntryDisabler | None = None,
            sub_area_id: str | None = None,
            deleted_at: datetime | None = None,
            manufacturer: Info | None = None,
            configuration_url: Info | None = None) -> ItemDevice:
    return ItemDevice(id="d",
                      exists=True,
                      name="Lampe",
                      name_by_user=name_by_user,
                      area_id=area_id,
                      via_device_id=None,
                      entry_type=None,
                      label_ids=label_ids,
                      disabled_by=disabled_by,
                      integration_id=integration_id,
                      category_id=None,
                      merged_into_id=None,
                      person_id=None,
                      sub_area_id=sub_area_id,
                      deleted_at=deleted_at,
                      description=None,
                      manufacturer=manufacturer or InfoIntegration("Signify"),
                      model=InfoIntegration(None),
                      model_id=InfoIntegration(None),
                      sw_version=InfoIntegration(None),
                      hw_version=InfoIntegration(None),
                      serial_number=InfoIntegration(None),
                      configuration_url=configuration_url or InfoIntegration(None))


def test_effective_area() -> None:
    assert _device().effective_area == "kueche"
    assert _device(sub_area_id="s").effective_area == "s"
    assert _device(area_id=None).effective_area is None


def test_display_name() -> None:
    assert _device().display_name == "Lampe"
    assert _device(name_by_user="Deckenlampe").display_name == "Deckenlampe"


def test_own_device() -> None:
    assert not _device().is_own
    assert not _device().can_delete
    assert _device(integration_id="device_manager").is_own
    assert _device(integration_id="device_manager").can_delete


def test_rename_foreign_sets_name_by_user() -> None:
    device = _device()
    device.rename(" Deckenlampe ")
    assert device.get(KEY.NAME_BY_USER) == "Deckenlampe"
    assert device.get(KEY.NAME) == "Lampe"
    device.reset_name()
    assert device.display_name == "Lampe"


def test_rename_own_sets_name() -> None:
    device = _device(integration_id="device_manager")
    device.rename("Sensor")
    assert device.get(KEY.NAME) == "Sensor"
    assert device.get(KEY.NAME_BY_USER) is None
    with pytest.raises(ErrorRule):
        device.rename(" ")


def test_via_device_and_entry_type_only_own() -> None:
    own = _device(integration_id="device_manager")
    own.set_via_device("hub")
    own.set_entry_type(EnumDeviceEntryType.SERVICE)
    assert own.changes(EnumMemberSource.HA) == {KEY.VIA_DEVICE_ID: "hub", KEY.ENTRY_TYPE: EnumDeviceEntryType.SERVICE}
    with pytest.raises(ErrorRule):
        own.set_via_device("d")
    with pytest.raises(ErrorRule):
        own.set_entry_type(EnumDeviceEntryType.UNKNOWN)
    foreign = _device()
    with pytest.raises(ErrorRule):
        foreign.set_via_device("hub")
    with pytest.raises(ErrorRule):
        foreign.set_entry_type(None)
    assert not foreign.changes(EnumMemberSource.HA)


def test_labels() -> None:
    device = _device()
    device.add_labels(frozenset({"b", "c"}))
    device.remove_labels(frozenset({"a", "x"}))
    assert device.get(KEY.LABEL_IDS) == frozenset({"b", "c"})
    assert KEY.LABEL_IDS in device.changes(EnumMemberSource.HA)


def test_enable_disable() -> None:
    device = _device()
    device.disable()
    assert device.disabled
    assert device.get(KEY.DISABLED_BY) is EnumDeviceEntryDisabler.USER
    device.enable()
    assert not device.disabled


def test_disable_keeps_existing_reason() -> None:
    device = _device(disabled_by=EnumDeviceEntryDisabler.INTEGRATION)
    device.disable()
    assert device.get(KEY.DISABLED_BY) is EnumDeviceEntryDisabler.INTEGRATION
    assert not device.changes(EnumMemberSource.HA)


def test_enable_blocked_by_config_entry() -> None:
    device = _device(disabled_by=EnumDeviceEntryDisabler.CONFIG_ENTRY)
    assert not device.can_enable
    with pytest.raises(ErrorRule) as caught:
        device.enable()
    assert caught.value.code == "enable_blocked"


def test_merge() -> None:
    device = _device()
    device.merge_into("ziel")
    assert device.is_merged
    assert device.get(KEY.MERGED_INTO_ID) == "ziel"
    device.unmerge()
    assert not device.is_merged
    with pytest.raises(ErrorRule) as caught:
        device.merge_into("d")
    assert caught.value.code == "merge_into_self"


def test_dm_changes_json() -> None:
    device = _device()
    device.set(KEY.CATEGORY_ID, "licht")
    device.mark_deleted(NOW)
    assert device.changes_json(EnumMemberSource.DM) == {"category_id": "licht",
                                                        "deleted_at": NOW.isoformat()}


def test_set_and_reset_info() -> None:
    device = _device()
    device.set_info(KEY.MANUFACTURER, "Philips")
    assert device.get(KEY.MANUFACTURER) == InfoOverridden("Philips", original="Signify")
    device.reset_info(KEY.MANUFACTURER)
    assert device.get(KEY.MANUFACTURER) == InfoIntegration("Signify")
    assert not device.changes(EnumMemberSource.INFO)


def test_set_info_own() -> None:
    device = _device(integration_id="device_manager", manufacturer=InfoOwn("Ich"))
    device.set_info(KEY.MANUFACTURER, None)
    assert device.get(KEY.MANUFACTURER) == InfoOwn(None)


@pytest.mark.parametrize("url", ["http://192.168.1.10", "https://tv.local:8443/setup?a=1", "http://[fe80::1]/",
                                 "homeassistant://config/integrations", None])
def test_configuration_url_accepts_valid_url_and_none(url: str | None) -> None:
    device = _device(configuration_url=InfoIntegration("http://alt.local"))
    device.set_info(KEY.CONFIGURATION_URL, url)
    assert device.get(KEY.CONFIGURATION_URL) == InfoOverridden(url, original="http://alt.local")


@pytest.mark.parametrize("url", ["ftp://tv.local", "tv.local", "http://", "http://:80", "http:///setup", "http://[",
                                 "http://tv.local:abc", "http://tv local", "javascript:alert(1)"])
def test_configuration_url_rejects_invalid_url(url: str) -> None:
    device = _device()
    with pytest.raises(ErrorRule) as caught:
        device.set_info(KEY.CONFIGURATION_URL, url)
    assert caught.value.code == "url_invalid"
    assert not device.changes(EnumMemberSource.INFO)


def test_accept_external_info() -> None:
    device = _device(manufacturer=InfoOverridden("Philips", original="Signify"))
    device.accept_external_info(KEY.MANUFACTURER, "Signify NV")
    assert device.get(KEY.MANUFACTURER) == InfoOverridden("Philips", original="Signify NV")


def test_accept_external_info_not_overridden_changes_nothing() -> None:
    device = _device()
    device.accept_external_info(KEY.MANUFACTURER, "Neu")
    assert not device.changes(EnumMemberSource.INFO)


def test_foreign_key_is_not_info() -> None:
    device = _device()
    assert device.can_set_info(KEY.SERIAL_NUMBER)
    foreign = MemberKey[Info](source=EnumMemberSource.INFO,
                              name="entity_category")
    assert not device.can_set_info(foreign)
    with pytest.raises(ErrorRule) as caught:
        device.set_info(foreign, "x")
    assert caught.value.code == "key_invalid"
