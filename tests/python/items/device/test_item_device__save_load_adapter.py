"""Tests für SaveLoadAdapterDevice.

Test-Registry und Test-Integrationseinträge erfüllen die Protocols strukturell.
"""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Any

import pytest

from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorSource
from custom_components.device_manager.python.framework.ha import EnumDeviceEntryDisabler, EnumDeviceEntryType
from custom_components.device_manager.python.framework.item import EnumMemberSource
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.device import DeviceMemberKey, SaveLoadAdapterDevice, conflict_key
from custom_components.device_manager.python.items.info import InfoIntegration, InfoOverridden, InfoOwn

DEVICES = EnumSourceFileSection.DEVICES
KEY = DeviceMemberKey


@dataclass(frozen=True)
class DeviceEntryTest:
    """Gerät wie ``homeassistant.helpers.device_registry.DeviceEntry``."""

    id: str
    name: str | None = None
    name_by_user: str | None = None
    area_id: str | None = None
    via_device_id: str | None = None
    entry_type: str | None = None
    configuration_url: str | None = None
    labels: set[str] = field(default_factory=set)
    disabled_by: str | None = None
    config_entry_id: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    model_id: str | None = None
    sw_version: str | None = None
    hw_version: str | None = None
    serial_number: str | None = None


@dataclass(frozen=True)
class ConfigEntryTest:
    domain: str


class ConfigEntriesTest:
    def __init__(self) -> None:
        self.entries = {"hue_entry": ConfigEntryTest("hue"),
                        "dm_entry": ConfigEntryTest("device_manager")}

    def async_get_entry(self, entry_id: str) -> ConfigEntryTest | None:
        return self.entries.get(entry_id)


class DeviceRegistryTest:
    """Geräte im Speicher; merkt sich die Aufrufe von ``async_update_device``."""

    def __init__(self, devices: list[DeviceEntryTest]) -> None:
        self.entries = {device.id: device for device in devices}
        self.updates: list[tuple[str, dict[str, Any]]] = []
        self.reject = False

    @property
    def devices(self) -> list[DeviceEntryTest]:
        return list(self.entries.values())

    def async_get(self, device_id: str) -> DeviceEntryTest | None:
        return self.entries.get(device_id)

    def async_get_or_create(self,
                            *,
                            config_entry_id: str,
                            identifiers: set[tuple[str, str]] | None = None,
                            manufacturer: str | None = None,
                            model: str | None = None,
                            name: str | None = None) -> DeviceEntryTest:
        entry = DeviceEntryTest(f"new{len(self.entries)}",
                                name=name,
                                config_entry_id=config_entry_id,
                                manufacturer=manufacturer,
                                model=model)
        self.entries[entry.id] = entry
        return entry

    def async_update_device(self,
                            device_id: str,
                            **values: Any) -> DeviceEntryTest | None:
        if self.reject:
            raise ValueError("ungültig")
        self.updates.append((device_id, values))
        entry = replace(self.entries[device_id], **values)
        self.entries[device_id] = entry
        return entry

    def async_remove_device(self, device_id: str) -> None:
        del self.entries[device_id]


HUE = DeviceEntryTest("hue1",
                      name="Lampe",
                      labels={"licht"},
                      config_entry_id="hue_entry",
                      manufacturer="Signify",
                      model="LCT001")
OWN = DeviceEntryTest("own1",
                      name="Eigenes",
                      config_entry_id="dm_entry",
                      manufacturer="Ich")


class Setup:
    def __init__(self, source_file: SourceFile) -> None:
        self.registry = DeviceRegistryTest([HUE, OWN])
        self.source_file = source_file
        self.conflict_guard = ConflictGuard(limit=1,
                                            window_seconds=30)
        self.adapter = SaveLoadAdapterDevice(device_registry=self.registry,
                                             config_entries=ConfigEntriesTest(),
                                             config_entry_id="dm_entry",
                                             source_file=source_file,
                                             conflict_guard=self.conflict_guard)


@pytest.fixture
def setup(source_file: SourceFile) -> Setup:
    return Setup(source_file)


def test_load_combines_ha_and_file(setup: Setup) -> None:
    setup.source_file.set_values(DEVICES, "hue1", {"person_id": "marc",
                                                   "deleted_at": "2026-12-01T10:00:00+00:00",
                                                   "model": {"value": "Hue Bulb", "original": "LCT001"}})
    device = setup.adapter.load("hue1")
    assert device.exists
    assert device.get(KEY.NAME) == "Lampe"
    assert device.get(KEY.LABEL_IDS) == frozenset({"licht"})
    assert device.get(KEY.INTEGRATION_ID) == "hue"
    assert device.get(KEY.PERSON_ID) == "marc"
    assert device.get(KEY.DELETED_AT) == datetime(2026, 12, 1, 10, tzinfo=UTC)
    assert device.get(KEY.MANUFACTURER) == InfoIntegration("Signify")
    assert device.get(KEY.MODEL) == InfoOverridden("Hue Bulb", original="LCT001")


def test_disabled_by_becomes_our_enum(setup: Setup) -> None:
    setup.registry.entries["hue1"] = replace(HUE, disabled_by="user")
    assert setup.adapter.load("hue1").get(KEY.DISABLED_BY) is EnumDeviceEntryDisabler.USER
    assert setup.adapter.load("own1").get(KEY.DISABLED_BY) is None


def test_unknown_disabled_by_becomes_unknown_with_warning(setup: Setup, caplog: pytest.LogCaptureFixture) -> None:
    setup.registry.entries["hue1"] = replace(HUE, disabled_by="neu")
    device = setup.adapter.load("hue1")
    assert device.get(KEY.DISABLED_BY) is EnumDeviceEntryDisabler.UNKNOWN
    assert device.disabled
    assert device.can_enable
    assert "'neu'" in caplog.text
    device.disable()
    assert not device.changes(EnumMemberSource.HA)


def test_entry_type_becomes_our_enum_unknown_with_warning(setup: Setup, caplog: pytest.LogCaptureFixture) -> None:
    assert setup.adapter.load("own1").get(KEY.ENTRY_TYPE) is None
    setup.registry.entries["own1"] = replace(OWN, entry_type="service")
    assert setup.adapter.load("own1").get(KEY.ENTRY_TYPE) is EnumDeviceEntryType.SERVICE
    setup.registry.entries["own1"] = replace(OWN, entry_type="neu")
    assert setup.adapter.load("own1").get(KEY.ENTRY_TYPE) is EnumDeviceEntryType.UNKNOWN
    assert "'neu'" in caplog.text


def test_disable_writes_enum_to_ha(setup: Setup) -> None:
    device = setup.adapter.load("hue1")
    device.disable()
    setup.adapter.save(device)
    assert setup.registry.updates == [("hue1", {"disabled_by": EnumDeviceEntryDisabler.USER})]


def test_own_device_gets_info_own(setup: Setup) -> None:
    device = setup.adapter.load("own1")
    assert device.is_own
    assert device.get(KEY.MANUFACTURER) == InfoOwn("Ich")


def test_device_only_in_file_does_not_exist_in_ha(setup: Setup) -> None:
    setup.source_file.set_values(DEVICES, "gone", {"category_id": "licht"})
    device = setup.adapter.load("gone")
    assert not device.exists
    assert device.get(KEY.NAME) == ""
    assert device.get(KEY.INTEGRATION_ID) is None
    assert device.get(KEY.CATEGORY_ID) == "licht"
    assert {device.id for device in setup.adapter.load_all()} == {"hue1", "own1", "gone"}


def test_unknown_device_is_not_found(setup: Setup) -> None:
    assert not setup.adapter.exists("x")
    with pytest.raises(ErrorNotFound):
        setup.adapter.load("x")


def test_invalid_file_data_is_error_source(setup: Setup) -> None:
    setup.source_file.set_values(DEVICES, "hue1", {"person_id": 5})
    with pytest.raises(ErrorSource) as info:
        setup.adapter.load("hue1")
    assert info.value.code == "data_invalid"


def test_load_by_reference_uses_file(setup: Setup) -> None:
    setup.source_file.set_values(DEVICES, "hue1", {"merged_into_id": "own1", "person_id": "marc"})
    setup.source_file.set_values(DEVICES, "own1", {"person_id": "anna"})
    assert [device.id for device in setup.adapter.load_by_merged_into("own1")] == ["hue1"]
    assert [device.id for device in setup.adapter.load_by_person("anna")] == ["own1"]
    assert setup.adapter.load_by_category("licht") == []
    assert setup.adapter.load_by_sub_area("flur") == []


def test_save_writes_only_changes_ha_first(setup: Setup) -> None:
    device = setup.adapter.load("hue1")
    device.rename("Stehlampe")
    device.add_labels(frozenset({"flur"}))
    device.set(KEY.PERSON_ID, "marc")
    setup.adapter.save(device)
    assert setup.registry.updates == [("hue1", {"name_by_user": "Stehlampe", "labels": {"licht", "flur"}})]
    assert setup.source_file.entry(DEVICES, "hue1") == {"person_id": "marc"}
    assert not device.changes(KEY.PERSON_ID.source)


def test_save_overridden_info_goes_to_ha_and_file_reset_removes_it(setup: Setup) -> None:
    device = setup.adapter.load("hue1")
    device.set_info(KEY.MANUFACTURER, "Philips")
    setup.adapter.save(device)
    assert setup.registry.entries["hue1"].manufacturer == "Philips"
    assert setup.source_file.entry(DEVICES, "hue1") == {"manufacturer": {"value": "Philips", "original": "Signify"}}
    device = setup.adapter.load("hue1")
    device.reset_info(KEY.MANUFACTURER)
    setup.adapter.save(device)
    assert setup.registry.entries["hue1"].manufacturer == "Signify"
    assert setup.source_file.entry(DEVICES, "hue1") == {}


def test_given_up_device_keeps_foreign_value_in_ha(setup: Setup) -> None:
    setup.conflict_guard.register(conflict_key("hue1"))
    setup.conflict_guard.register(conflict_key("hue1"))
    device = setup.adapter.load("hue1")
    device.set_info(KEY.MANUFACTURER, "Philips")
    setup.adapter.save(device)
    assert setup.registry.updates == []
    assert setup.source_file.entry(DEVICES, "hue1") == {"manufacturer": {"value": "Philips", "original": "Signify"}}


def test_device_missing_in_ha_writes_only_file(setup: Setup) -> None:
    setup.source_file.set_values(DEVICES, "gone", {"category_id": "licht"})
    device = setup.adapter.load("gone")
    device.set(KEY.CATEGORY_ID, None)
    setup.adapter.save(device)
    assert setup.registry.updates == []
    assert setup.source_file.entry(DEVICES, "gone") == {"category_id": None}


def test_ha_rejection_keeps_changes_open(setup: Setup) -> None:
    setup.registry.reject = True
    device = setup.adapter.load("hue1")
    device.set(KEY.AREA_ID, "flur")
    with pytest.raises(ErrorSource) as info:
        setup.adapter.save(device)
    assert info.value.code == "ha_rejected"
    assert "„Lampe“" in info.value.message
    assert device.changes(KEY.AREA_ID.source)


def test_create_own_remove_and_discard(setup: Setup) -> None:
    device = setup.adapter.create_own(name="  Sensor  ", manufacturer="Ich", model=None)
    assert device.is_own
    assert device.get(KEY.NAME) == "Sensor"
    assert device.get(KEY.MANUFACTURER) == InfoOwn("Ich")
    setup.adapter.remove(device)
    assert device.id not in setup.registry.entries
    setup.source_file.set_values(DEVICES, "hue1", {"person_id": "marc"})
    setup.adapter.discard(setup.adapter.load("hue1"))
    assert setup.source_file.entry(DEVICES, "hue1") is None
