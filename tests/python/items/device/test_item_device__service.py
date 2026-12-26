"""Tests für ServiceDevice und ApiDevice, Panel-Befehle.

Test-Registries aus den Tests der anderen Items; Test-Verbindung aus
``test_item_floor__service``, Test-Notifier aus ``test_notifier``.
"""

import asyncio
from collections.abc import Coroutine
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import Error, ErrorNotFound, ErrorRelation, ErrorRule
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.area import SaveLoadAdapterArea, SaveLoadAdapterSubArea
from custom_components.device_manager.python.items.category import SaveLoadAdapterCategory
from custom_components.device_manager.python.items.device import DeviceMemberKey, SaveLoadAdapterDevice
from custom_components.device_manager.python.items.device.item_device__api import ApiDevice
from custom_components.device_manager.python.items.device.item_device__listener import ListenerDevice
from custom_components.device_manager.python.items.device.item_device__service import ServiceDevice
from custom_components.device_manager.python.items.entity import SaveLoadAdapterEntity
from custom_components.device_manager.python.items.info import InfoIntegration, InfoOverridden
from custom_components.device_manager.python.items.label import SaveLoadAdapterLabel
from custom_components.device_manager.python.items.person import SaveLoadAdapterPerson
from tests.python.framework.notifier.test_notifier import NotifierTest
from tests.python.items.area.test_item_area import AreaEntryTest, AreaRegistryTest
from tests.python.items.device.test_item_device__save_load_adapter import (HUE,
                                                                           OWN,
                                                                           ConfigEntriesTest,
                                                                           DeviceEntryTest,
                                                                           DeviceRegistryTest)
from tests.python.items.entity.test_item_entity__save_load_adapter import EntityEntryTest, EntityRegistryTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest, EventBusTest
from tests.python.items.label.test_item_label import LabelEntryTest, LabelRegistryTest
from tests.python.items.person.test_item_person import StateMachineTest, StateTest

KEY = DeviceMemberKey
DEVICES = EnumSourceFileSection.DEVICES
ENTITIES = EnumSourceFileSection.ENTITIES
PLUG = DeviceEntryTest("plug1", name="Stecker", config_entry_id="hue_entry")
NOW = datetime(2026, 12, 13, tzinfo=UTC)


class Setup:
    """Geräte ``hue1``, ``plug1``, eigenes ``own1``; Schlafzimmer mit Unterbereich „Bett“ (HA-Bereich ``bett``)."""

    def __init__(self, source_file: SourceFile) -> None:
        self.source_file = source_file
        source_file.set_values(EnumSourceFileSection.SUB_AREAS, "s1",
                               {"parent_id": "schlaf", "name": "Bett", "ha_area_id": "bett"})
        source_file.set_values(EnumSourceFileSection.CATEGORIES, "licht",
                               {"name": "Licht", "icon": "mdi:lamp", "parent_id": None, "position": 0})
        source_file.set_values(EnumSourceFileSection.MANAGED_LABELS, "marc",
                               {"managed_kind": "person", "managed_target_id": "p_marc", "created": True})
        self.registry = DeviceRegistryTest([HUE, PLUG, OWN])
        self.entity_registry = EntityRegistryTest([])
        self.conflict_guard = ConflictGuard(limit=2, window_seconds=30)
        self.notifier = NotifierTest()
        self.now = NOW
        self.devices = SaveLoadAdapterDevice(device_registry=self.registry,
                                             config_entries=ConfigEntriesTest(),
                                             config_entry_id="dm_entry",
                                             source_file=source_file,
                                             conflict_guard=ConflictGuard(limit=5, window_seconds=30))
        areas = AreaRegistryTest([AreaEntryTest("schlaf", "Schlafzimmer"), AreaEntryTest("bett", "Bett")])
        labels = LabelRegistryTest([LabelEntryTest("urlaub", "Urlaub"), LabelEntryTest("marc", "Marc")])
        persons = SaveLoadAdapterPerson(states=StateMachineTest([StateTest("person.marc", {"id": "p_marc"})]),
                                        is_started=lambda: True,
                                        source_file=source_file)
        self.service = ServiceDevice(lock=asyncio.Lock(),
                                     syncs=(),
                                     notify_updated=lambda: None,
                                     save_load_adapter_device=self.devices,
                                     save_load_adapter_entity=SaveLoadAdapterEntity(
                                         entity_registry=self.entity_registry,
                                         source_file=source_file,
                                         conflict_guard=self.conflict_guard),
                                     save_load_adapter_area=SaveLoadAdapterArea(area_registry=areas),
                                     save_load_adapter_sub_area=SaveLoadAdapterSubArea(source_file=source_file),
                                     save_load_adapter_category=SaveLoadAdapterCategory(source_file=source_file),
                                     save_load_adapter_person=persons,
                                     save_load_adapter_label=SaveLoadAdapterLabel(label_registry=labels,
                                                                                  source_file=source_file),
                                     conflict_guard=self.conflict_guard,
                                     notifier=self.notifier,
                                     now=lambda: self.now)

    def stored(self, device_id: str) -> object:
        return self.source_file.entry(DEVICES, device_id)


async def test_assign_category_and_person_for_several_devices(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.assign_category(["hue1", "plug1"], "licht")
    await setup.service.assign_person(["hue1"], "p_marc")
    assert setup.stored("hue1") == {"category_id": "licht", "person_id": "p_marc"}
    assert setup.stored("plug1") == {"category_id": "licht"}
    with pytest.raises(ErrorNotFound):
        await setup.service.assign_person(["hue1"], "p_weg")
    with pytest.raises(ErrorNotFound):
        await setup.service.assign_category(["gibts_nicht"], None)


@pytest.mark.parametrize(("target", "area_id", "sub_area_id"), [("schlaf", "schlaf", None),
                                                                ("s1", "schlaf", "s1"),
                                                                ("bett", "schlaf", "s1"),
                                                                (None, None, None)])
async def test_set_area(source_file: SourceFile,
                        target: str | None,
                        area_id: str | None,
                        sub_area_id: str | None) -> None:
    setup = Setup(source_file)
    await setup.service.set_area(["hue1"], target)
    device = setup.devices.load("hue1")
    assert (device.get(KEY.AREA_ID), device.get(KEY.SUB_AREA_ID)) == (area_id, sub_area_id)


async def test_set_labels_protects_managed_labels(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.registry.entries["hue1"] = DeviceEntryTest("hue1", name="Lampe", labels={"licht", "marc"},
                                                     config_entry_id="hue_entry")
    await setup.service.set_labels(["hue1"], frozenset({"urlaub"}), frozenset({"licht", "marc"}))
    assert setup.registry.entries["hue1"].labels == {"urlaub", "marc"}
    with pytest.raises(ErrorNotFound):
        await setup.service.set_labels(["hue1"], frozenset({"marc"}), frozenset())


async def test_create_own_assigns_in_one_work(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    device = await setup.service.create_own(name=" Neu ", manufacturer=None, model=None, entry_type=None,
                                            category_id="licht", area_id="s1", person_id=None, label_id="urlaub")
    entry = setup.registry.entries[device.id]
    assert (entry.name, entry.area_id, entry.labels) == ("Neu", "schlaf", {"urlaub"})
    assert setup.stored(device.id) == {"category_id": "licht", "sub_area_id": "s1"}


async def test_create_own_checks_targets_before_creating(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    with pytest.raises(ErrorNotFound):
        await setup.service.create_own(name="Neu", manufacturer=None, model=None, entry_type=None,
                                       category_id=None, area_id="keller", person_id=None, label_id=None)
    assert len(setup.registry.entries) == 3


async def test_create_with_and_without_entry_type(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    connection = ConnectionTest()
    api = ApiDevice(service_device=setup.service)
    await api.create(connection, {"id": 1, "name": "Wetter", "entry_type": "service"})
    await api.create(connection, {"id": 2, "name": "Lampe"})
    await api.create(connection, {"id": 3, "name": "Falsch", "entry_type": "gateway"})
    assert connection.results == [(1, {"device_id": "new3"}), (2, {"device_id": "new4"})]
    assert [(msg_id, code) for msg_id, code, _ in connection.errors] == [(3, "entry_type_invalid")]
    assert setup.registry.entries["new3"].entry_type == "service"
    assert setup.registry.entries["new4"].entry_type is None
    assert len(setup.registry.entries) == 5


async def test_delete_only_own_devices(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    with pytest.raises(ErrorRule) as info:
        await setup.service.delete("hue1")
    assert info.value.code == "not_own"
    source_file.set_values(DEVICES, "own1", {"category_id": "licht"})
    await setup.service.delete("own1")
    assert "own1" not in setup.registry.entries
    assert setup.stored("own1") is None


async def test_delete_returns_entities_and_releases_merged(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.entity_registry.entities["sensor.a"] = EntityEntryTest("r1", "sensor.a", device_id="own1")
    setup.entity_registry.entities["sensor.b"] = EntityEntryTest("r2", "sensor.b", device_id="own1")
    source_file.set_values(ENTITIES, "r1", {"device_pinned": True,
                                            "device_id": {"value": "own1", "original": "hue1"}})
    source_file.set_values(DEVICES, "plug1", {"merged_into_id": "own1"})
    with pytest.raises(ErrorRelation) as info:
        await setup.service.delete("own1")
    assert info.value.code == "has_entities"
    assert "own1" in setup.registry.entries
    del setup.entity_registry.entities["sensor.b"]
    await setup.service.delete("own1")
    assert setup.entity_registry.entities["sensor.a"].device_id == "hue1"
    assert source_file.entry(ENTITIES, "r1") == {"device_pinned": False}
    assert setup.stored("plug1") == {"merged_into_id": None}
    assert "own1" not in setup.registry.entries


async def test_merge_moves_children_and_rejects_merged_target(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.merge("plug1", ["hue1"])
    await setup.service.merge("own1", ["plug1", "own1"])
    assert setup.stored("hue1") == {"merged_into_id": "own1"}
    assert setup.stored("plug1") == {"merged_into_id": "own1"}
    with pytest.raises(ErrorRelation):
        await setup.service.merge("hue1", ["own1"])
    await setup.service.unmerge("hue1")
    assert setup.stored("hue1") == {"merged_into_id": None}


@pytest.mark.parametrize(("value", "reset", "name_by_user"), [("Licht", False, "Licht"),
                                                              ("Lampe", False, None),
                                                              (None, False, None),
                                                              ("Licht", True, None)])
async def test_update_info_name_of_foreign_device(source_file: SourceFile,
                                                  value: str | None,
                                                  reset: bool,
                                                  name_by_user: str | None) -> None:
    setup = Setup(source_file)
    setup.registry.entries["hue1"] = DeviceEntryTest("hue1", name="Lampe", name_by_user="Alt",
                                                     config_entry_id="hue_entry")
    await setup.service.update_info("hue1", "name", value, reset)
    assert setup.registry.entries["hue1"].name_by_user == name_by_user


async def test_update_info_name_of_own_device(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update_info("own1", "name", "Mein Gerät", False)
    await setup.service.update_info("own1", "name", None, False)
    assert setup.registry.entries["own1"].name == "Mein Gerät"


async def test_update_info_overrides_and_back_to_original(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update_info("hue1", "model", "Bloom", False)
    assert setup.devices.load("hue1").get(KEY.MODEL) == InfoOverridden("Bloom", original="LCT001")
    await setup.service.update_info("hue1", "model", "LCT001", False)
    assert setup.devices.load("hue1").get(KEY.MODEL) == InfoIntegration("LCT001")
    with pytest.raises(ErrorRule) as info:
        await setup.service.update_info("hue1", "area_id", "x", False)
    assert info.value.code == "key_invalid"


async def test_configuration_url_overrides_and_resets(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.registry.entries["hue1"] = replace(HUE, configuration_url="http://hue.local")
    await setup.service.update_info("hue1", "configuration_url", "https://neu.local", False)
    assert setup.registry.entries["hue1"].configuration_url == "https://neu.local"
    assert setup.stored("hue1") == {"configuration_url": {"value": "https://neu.local",
                                                          "original": "http://hue.local"}}
    await setup.service.update_info("hue1", "configuration_url", None, True)
    assert setup.registry.entries["hue1"].configuration_url == "http://hue.local"
    assert setup.stored("hue1") == {}


async def test_configuration_url_from_integration_becomes_original(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update_info("hue1", "configuration_url", "https://neu.local", False)
    setup.registry.entries["hue1"] = replace(HUE, configuration_url="http://hue2.local")
    await setup.service.handle_info_changed("hue1", [KEY.CONFIGURATION_URL])
    assert setup.registry.entries["hue1"].configuration_url == "https://neu.local"
    assert setup.devices.load("hue1").get(KEY.CONFIGURATION_URL) == InfoOverridden("https://neu.local",
                                                                                   original="http://hue2.local")


async def test_configuration_url_of_own_device_only_in_ha(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update_info("own1", "configuration_url", "homeassistant://config/areas", False)
    assert setup.registry.entries["own1"].configuration_url == "homeassistant://config/areas"
    assert not setup.stored("own1")
    await setup.service.update_info("own1", "configuration_url", None, False)
    assert setup.registry.entries["own1"].configuration_url is None


@pytest.mark.parametrize("device_id", ["hue1", "own1"])
@pytest.mark.parametrize("url", ["ftp://hue.local", "hue.local", "http://"])
async def test_invalid_configuration_url_writes_nothing(source_file: SourceFile, device_id: str, url: str) -> None:
    setup = Setup(source_file)
    with pytest.raises(ErrorRule) as info:
        await setup.service.update_info(device_id, "configuration_url", url, False)
    assert info.value.code == "url_invalid"
    assert setup.registry.updates == []
    assert setup.stored(device_id) is None


async def test_via_device_of_own_device_sets_and_clears(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update_info("own1", "via_device_id", "hue1", False)
    assert setup.registry.entries["own1"].via_device_id == "hue1"
    await setup.service.update_info("own1", "via_device_id", None, False)
    assert setup.registry.entries["own1"].via_device_id is None
    assert not setup.stored("own1")


async def test_via_device_cleared_by_ha_stays_empty(source_file: SourceFile) -> None:
    """HA leert den Verweis, wenn das verbundene Gerät gelöscht wird."""
    setup = Setup(source_file)
    await setup.service.update_info("own1", "via_device_id", "hue1", False)
    del setup.registry.entries["hue1"]
    setup.registry.entries["own1"] = replace(setup.registry.entries["own1"], via_device_id=None)
    setup.registry.updates.clear()
    await setup.service.handle_removed("hue1")
    await setup.service.apply_all_overridden()
    await setup.service.update_info("own1", "model", "M1", False)
    assert setup.registry.updates == [("own1", {"model": "M1"})]
    assert setup.registry.entries["own1"].via_device_id is None


async def test_entry_type_of_own_device_sets_and_clears(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update_info("own1", "entry_type", "service", False)
    assert setup.registry.entries["own1"].entry_type == "service"
    await setup.service.update_info("own1", "entry_type", None, False)
    assert setup.registry.entries["own1"].entry_type is None
    assert not setup.stored("own1")


@pytest.mark.parametrize(("device_id", "key", "value", "code"), [
    ("own1", "via_device_id", "own1", "via_self"),
    ("own1", "via_device_id", "weg", "not_found"),
    ("own1", "entry_type", "gateway", "entry_type_invalid"),
    ("own1", "entry_type", "unknown", "entry_type_invalid"),
    ("hue1", "via_device_id", "plug1", "not_own"),
    ("hue1", "via_device_id", None, "not_own"),
    ("hue1", "entry_type", "service", "not_own"),
    ("hue1", "entry_type", None, "not_own")])
async def test_rejected_via_device_or_entry_type_writes_nothing(source_file: SourceFile,
                                                                device_id: str,
                                                                key: str,
                                                                value: str | None,
                                                                code: str) -> None:
    setup = Setup(source_file)
    with pytest.raises(Error) as info:
        await setup.service.update_info(device_id, key, value, False)
    assert info.value.code == code
    assert setup.registry.updates == []
    assert setup.stored(device_id) is None


async def test_set_description_strips_and_empty_removes(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.set_description("hue1", "  über dem Bett ")
    assert setup.stored("hue1") == {"description": "über dem Bett"}
    await setup.service.set_description("hue1", " ")
    assert setup.devices.load("hue1").get(KEY.DESCRIPTION) is None


async def test_api_translates_unassigned_and_answers(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    connection = ConnectionTest()
    api = ApiDevice(service_device=setup.service)
    await api.assign_category(connection, {"id": 1, "device_ids": ["hue1"], "category_id": "licht"})
    await api.assign_category(connection, {"id": 2, "device_ids": ["hue1"], "category_id": "unassigned"})
    await api.create(connection, {"id": 3, "name": "Neu", "manufacturer": " ", "person_id": "unassigned"})
    await api.delete(connection, {"id": 4, "device_id": "hue1"})
    assert connection.results == [(1, None), (2, None), (3, {"device_id": "new3"})]
    assert [(msg_id, code) for msg_id, code, _ in connection.errors] == [(4, "not_own")]
    assert setup.devices.load("hue1").get(KEY.CATEGORY_ID) is None


def test_api_commands() -> None:
    assert sorted(name for name, _, _ in api_commands(ApiDevice)) == [
        "device/assign", "device/assign_person", "device/create", "device/delete", "device/merge",
        "device/set_area", "device/set_description", "device/set_labels", "device/unmerge", "device/update_info"]


async def test_removed_keeps_data_returned_restores_expired_discards(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(DEVICES, "hue1", {"category_id": "licht"})
    del setup.registry.entries["hue1"]
    await setup.service.handle_removed("hue1")
    await setup.service.handle_removed("plug1")
    assert setup.stored("hue1") == {"category_id": "licht", "deleted_at": NOW.isoformat()}
    assert setup.stored("plug1") is None
    setup.registry.entries["hue1"] = HUE
    await setup.service.handle_returned("hue1")
    assert setup.devices.load("hue1").get(KEY.DELETED_AT) is None
    del setup.registry.entries["hue1"]
    await setup.service.handle_removed("hue1")
    setup.now = NOW + timedelta(days=29)
    await setup.service.discard_expired()
    assert setup.stored("hue1") is not None
    setup.now = NOW + timedelta(days=30)
    await setup.service.discard_expired()
    assert setup.stored("hue1") is None


async def test_info_changed_keeps_target_and_gives_up_with_one_message(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update_info("hue1", "model", "Bloom", False)
    await setup.service.handle_info_changed("hue1", [KEY.MODEL])
    assert setup.devices.load("hue1").get(KEY.MODEL) == InfoOverridden("Bloom", original="LCT001")
    for _ in range(3):
        setup.registry.entries["hue1"] = replace(setup.registry.entries["hue1"], model="LCT002")
        await setup.service.handle_info_changed("hue1", [KEY.MODEL])
    assert setup.registry.entries["hue1"].model == "LCT002"
    assert setup.devices.load("hue1").get(KEY.MODEL) == InfoOverridden("Bloom", original="LCT002")
    assert list(setup.notifier.open) == ["device_manager_conflict_device:hue1"]


async def test_start_and_reset_to_known_original_apply_target(source_file: SourceFile) -> None:
    """Die Integration setzt beim Neuladen das schon bekannte Original (E20)."""
    setup = Setup(source_file)
    source_file.set_values(DEVICES, "hue1", {"model": {"value": "Bloom", "original": "LCT001"}})
    await setup.service.apply_all_overridden()
    assert setup.registry.entries["hue1"].model == "Bloom"
    setup.registry.entries["hue1"] = replace(setup.registry.entries["hue1"], model="LCT001")
    await setup.service.handle_info_changed("hue1", [KEY.MODEL])
    assert setup.registry.entries["hue1"].model == "Bloom"
    setup.registry.entries["hue1"] = replace(setup.registry.entries["hue1"], model="LCT001")
    await setup.service.handle_returned("hue1")
    assert setup.registry.entries["hue1"].model == "Bloom"


@pytest.mark.parametrize(("area_id", "sub_area_id"), [("bett", "s1"),
                                                      ("schlaf", "s1"),
                                                      ("kueche", None)])
async def test_area_changed_adjusts_sub_area(source_file: SourceFile,
                                             area_id: str,
                                             sub_area_id: str | None) -> None:
    setup = Setup(source_file)
    source_file.set_values(DEVICES, "hue1", {"sub_area_id": "s1"})
    setup.registry.entries["hue1"] = replace(HUE, area_id=area_id)
    await setup.service.handle_area_changed("hue1")
    assert setup.devices.load("hue1").get(KEY.SUB_AREA_ID) == sub_area_id


async def test_listener_routes_events(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(DEVICES, "hue1", {"sub_area_id": "s1"})
    bus = EventBusTest()
    tasks: list[asyncio.Task[None]] = []

    def create_task(coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task
    listener = ListenerDevice(create_task=create_task,
                              bus=bus,
                              service_device=setup.service)
    listener.start()
    setup.registry.entries["hue1"] = replace(HUE, area_id="kueche")
    bus.fire("device_registry_updated", {"action": "update", "device_id": "hue1", "changes": {"area_id": "schlaf"}})
    bus.fire("device_registry_updated", {"action": "update", "device_id": "hue1", "changes": {"name": "x"}})
    del setup.registry.entries["plug1"]
    source_file.set_values(DEVICES, "plug1", {"category_id": "licht"})
    bus.fire("device_registry_updated", {"action": "remove", "device_id": "plug1"})
    await asyncio.gather(*tasks)
    assert len(tasks) == 2
    assert setup.devices.load("hue1").get(KEY.SUB_AREA_ID) is None
    assert setup.devices.load("plug1").get(KEY.DELETED_AT) == NOW
    listener.stop()
    assert not bus.listeners
