"""Tests für ServiceEntity, SyncEntity, ApiEntity und ListenerEntity (Class Scheme.md, 2.3)."""

import asyncio
from collections.abc import Coroutine
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRelation, ErrorRule
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.device import SaveLoadAdapterDevice
from custom_components.device_manager.python.items.entity import EntityMemberKey, SaveLoadAdapterEntity
from custom_components.device_manager.python.items.entity.item_entity__api import ApiEntity
from custom_components.device_manager.python.items.entity.item_entity__listener import ListenerEntity
from custom_components.device_manager.python.items.entity.item_entity__service import ServiceEntity
from custom_components.device_manager.python.items.entity.item_entity__sync import SyncEntity
from custom_components.device_manager.python.items.info import InfoIntegration, InfoOverridden
from custom_components.device_manager.python.items.label import SaveLoadAdapterLabel
from tests.python.framework.notifier.test_notifier import NotifierTest
from tests.python.items.device.test_item_device__save_load_adapter import (HUE,
                                                                           OWN,
                                                                           ConfigEntriesTest,
                                                                           DeviceEntryTest,
                                                                           DeviceRegistryTest)
from tests.python.items.entity.test_item_entity__save_load_adapter import EntityEntryTest, EntityRegistryTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest, EventBusTest
from tests.python.items.label.test_item_label import LabelEntryTest, LabelRegistryTest

KEY = EntityMemberKey
DEVICES = EnumSourceFileSection.DEVICES
ENTITIES = EnumSourceFileSection.ENTITIES
PLUG = DeviceEntryTest("plug1", name="Stecker", config_entry_id="hue_entry")
TEMP = EntityEntryTest("r1", "sensor.temp", original_name="Temperatur", labels={"marc"}, device_id="hue1")
POWER = EntityEntryTest("r2", "sensor.power", device_id="plug1")
NOW = datetime(2026, 12, 13, tzinfo=UTC)


class Setup:
    """Geräte ``hue1``, ``plug1``, eigenes ``own1``; ``sensor.temp`` an ``hue1``, ``sensor.power`` an ``plug1``."""

    def __init__(self, source_file: SourceFile) -> None:
        self.source_file = source_file
        source_file.set_values(EnumSourceFileSection.MANAGED_LABELS, "marc",
                               {"managed_kind": "person", "managed_target_id": "p_marc", "created": True})
        self.device_registry = DeviceRegistryTest([HUE, PLUG, OWN])
        self.registry = EntityRegistryTest([TEMP, POWER])
        self.conflict_guard = ConflictGuard(limit=2, window_seconds=30)
        self.notifier = NotifierTest()
        self.now = NOW
        self.devices = SaveLoadAdapterDevice(device_registry=self.device_registry,
                                             config_entries=ConfigEntriesTest(),
                                             config_entry_id="dm_entry",
                                             source_file=source_file,
                                             conflict_guard=self.conflict_guard)
        self.entities = SaveLoadAdapterEntity(entity_registry=self.registry,
                                              source_file=source_file,
                                              conflict_guard=self.conflict_guard)
        self.sync = SyncEntity(save_load_adapter_entity=self.entities,
                               save_load_adapter_device=self.devices,
                               conflict_guard=self.conflict_guard)
        labels = LabelRegistryTest([LabelEntryTest("urlaub", "Urlaub"), LabelEntryTest("marc", "Marc")])
        self.service = ServiceEntity(lock=asyncio.Lock(),
                                     syncs=(self.sync,),
                                     notify_updated=lambda: None,
                                     save_load_adapter_entity=self.entities,
                                     save_load_adapter_device=self.devices,
                                     save_load_adapter_label=SaveLoadAdapterLabel(label_registry=labels,
                                                                                  source_file=source_file),
                                     conflict_guard=self.conflict_guard,
                                     notifier=self.notifier,
                                     now=lambda: self.now)

    def device_of(self, entity_id: str) -> str | None:
        return self.registry.entities[entity_id].device_id

    def stored(self, id: str) -> object:
        return self.source_file.entry(ENTITIES, id)


async def test_move_pins_and_back_to_home_releases(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.move(["sensor.temp", "sensor.power"], "own1")
    assert (setup.device_of("sensor.temp"), setup.device_of("sensor.power")) == ("own1", "own1")
    assert setup.stored("r1") == {"device_pinned": True, "device_id": {"value": "own1", "original": "hue1"}}
    await setup.service.move(["sensor.temp"], "hue1")
    assert setup.device_of("sensor.temp") == "hue1"
    assert setup.stored("r1") == {"device_pinned": False}


async def test_move_checks_target(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(DEVICES, "plug1", {"merged_into_id": "hue1"})
    with pytest.raises(ErrorRelation):
        await setup.service.move(["sensor.temp"], "plug1")
    with pytest.raises(ErrorNotFound):
        await setup.service.move(["sensor.temp"], "weg")
    with pytest.raises(ErrorNotFound):
        await setup.service.move(["sensor.weg"], "own1")


async def test_sync_follows_merge_and_leaves_pinned(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.move(["sensor.temp"], "own1")
    source_file.set_values(DEVICES, "plug1", {"merged_into_id": "hue1"})
    source_file.set_values(DEVICES, "hue1", {"merged_into_id": "own1"})
    await setup.sync.run()
    assert setup.device_of("sensor.power") == "hue1"
    assert setup.device_of("sensor.temp") == "own1"
    assert setup.stored("r1") == {"device_pinned": True, "device_id": {"value": "own1", "original": "hue1"}}
    source_file.set_values(DEVICES, "plug1", {"merged_into_id": None})
    await setup.sync.run()
    assert setup.device_of("sensor.power") == "plug1"
    assert setup.stored("r2") == {}


async def test_set_labels_protects_managed_labels(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.set_labels(["sensor.temp"], frozenset({"urlaub"}), frozenset({"marc"}))
    assert setup.registry.entities["sensor.temp"].labels == {"urlaub", "marc"}
    with pytest.raises(ErrorNotFound):
        await setup.service.set_labels(["sensor.temp"], frozenset({"marc"}), frozenset())


async def test_removed_keeps_data_returned_restores_expired_discards(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(ENTITIES, "r1", {"device_pinned": True})
    del setup.registry.entities["sensor.temp"]
    del setup.registry.entities["sensor.power"]
    await setup.service.handle_removed()
    assert setup.stored("r1") == {"device_pinned": True, "deleted_at": NOW.isoformat()}
    assert setup.stored("r2") is None
    setup.registry.entities["sensor.temp"] = TEMP
    await setup.service.handle_returned("sensor.temp")
    assert setup.entities.load("r1").get(KEY.DELETED_AT) is None
    del setup.registry.entities["sensor.temp"]
    await setup.service.handle_removed()
    setup.now = NOW + timedelta(days=29)
    await setup.service.discard_expired()
    assert setup.stored("r1") is not None
    setup.now = NOW + timedelta(days=30)
    await setup.service.discard_expired()
    assert setup.stored("r1") is None


async def test_info_changed_keeps_target_and_gives_up_with_one_message(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.move(["sensor.temp"], "own1")
    await setup.service.handle_info_changed("sensor.temp", [KEY.DEVICE_ID])
    assert setup.entities.load("r1").get(KEY.DEVICE_ID) == InfoOverridden("own1", original="hue1")
    for _ in range(3):
        setup.registry.entities["sensor.temp"] = replace(setup.registry.entities["sensor.temp"], device_id="plug1")
        await setup.service.handle_info_changed("sensor.temp", [KEY.DEVICE_ID])
    assert setup.device_of("sensor.temp") == "plug1"
    assert setup.entities.load("r1").get(KEY.DEVICE_ID) == InfoOverridden("own1", original="plug1")
    assert list(setup.notifier.open) == ["device_manager_conflict_entity:r1"]


async def test_integration_resets_to_known_original_target_goes_back(source_file: SourceFile) -> None:
    """Shelly setzt beim Neuladen ``device_id`` wieder auf sein Gerät, das schon das Original ist (3.14.3)."""
    setup = Setup(source_file)
    await setup.service.move(["sensor.temp"], "own1")
    setup.registry.entities["sensor.temp"] = replace(setup.registry.entities["sensor.temp"], device_id="hue1")
    await setup.service.handle_info_changed("sensor.temp", [KEY.DEVICE_ID])
    assert setup.device_of("sensor.temp") == "own1"
    assert setup.entities.load("r1").get(KEY.DEVICE_ID) == InfoOverridden("own1", original="hue1")


async def test_start_and_return_apply_target_only_where_ha_differs(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(ENTITIES, "r1", {"device_pinned": True,
                                            "device_id": {"value": "own1", "original": "hue1"}})
    source_file.set_values(ENTITIES, "r2", {"device_pinned": True,
                                            "device_id": {"value": "plug1", "original": "hue1"}})
    updates: list[str] = []
    update_entity = setup.registry.async_update_entity

    def counted(entity_id: str, **values: Any) -> EntityEntryTest:
        updates.append(entity_id)
        return update_entity(entity_id, **values)
    setup.registry.async_update_entity = counted  # type: ignore[method-assign]
    await setup.service.apply_all_overridden()
    assert setup.device_of("sensor.temp") == "own1"
    assert updates == ["sensor.temp"]
    setup.registry.entities["sensor.temp"] = replace(setup.registry.entities["sensor.temp"], device_id="hue1")
    await setup.service.handle_returned("sensor.temp")
    assert setup.device_of("sensor.temp") == "own1"


async def test_api_answers(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    connection = ConnectionTest()
    api = ApiEntity(service_entity=setup.service)
    await api.move(connection, {"id": 1, "entity_ids": ["sensor.temp"], "device_id": "own1"})
    await api.set_labels(connection, {"id": 2, "entity_ids": ["sensor.temp"], "add": ["urlaub"]})
    await api.move(connection, {"id": 3, "entity_ids": ["sensor.weg"], "device_id": "own1"})
    assert connection.results == [(1, None), (2, None)]
    assert [(msg_id, code) for msg_id, code, _ in connection.errors] == [(3, "not_found")]
    assert setup.registry.entities["sensor.temp"].labels == {"marc", "urlaub"}

async def test_set_category_overrides_and_back_to_original_releases(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.set_category(["sensor.temp"], "diagnostic")
    assert setup.registry.entities["sensor.temp"].entity_category == "diagnostic"
    assert setup.stored("r1") == {"entity_category": {"value": "diagnostic", "original": None}}
    temp = setup.registry.entities["sensor.temp"]
    setup.registry.entities["sensor.temp"] = replace(temp, entity_category=None)
    await setup.service.handle_info_changed("sensor.temp", [KEY.ENTITY_CATEGORY])
    assert setup.registry.entities["sensor.temp"].entity_category == "diagnostic"
    await setup.service.set_category(["sensor.temp"], None)
    assert setup.registry.entities["sensor.temp"].entity_category is None
    assert setup.stored("r1") == {}
    with pytest.raises(ErrorRule):
        await setup.service.set_category(["sensor.temp"], "system")


def test_api_commands() -> None:
    assert sorted(name for name, _, _ in api_commands(ApiEntity)) == ["entity/move",
                                                                      "entity/set_category",
                                                                      "entity/set_labels"]


async def test_listener_routes_events(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    bus = EventBusTest()
    tasks: list[asyncio.Task[None]] = []

    def create_task(coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task
    listener = ListenerEntity(create_task=create_task,
                              bus=bus,
                              service_entity=setup.service)
    listener.start()
    source_file.set_values(ENTITIES, "r2", {"device_pinned": True})
    del setup.registry.entities["sensor.power"]
    bus.fire("entity_registry_updated", {"action": "remove", "entity_id": "sensor.power"})
    bus.fire("entity_registry_updated", {"action": "update", "entity_id": "sensor.temp", "changes": {"name": "x"}})
    bus.fire("entity_registry_updated", {"action": "update", "entity_id": "sensor.temp",
                                         "changes": {"device_id": "plug1"}})
    await asyncio.gather(*tasks)
    assert len(tasks) == 2
    assert setup.entities.load("r2").get(KEY.DELETED_AT) == NOW
    assert setup.entities.load("r1").get(KEY.DEVICE_ID) == InfoIntegration("hue1")
    listener.stop()
    assert not bus.listeners
