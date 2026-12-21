"""Tests für ServicePerson, SyncPerson, ApiPerson und ListenerPerson (Class Scheme.md, 2.7).

Test-StateMachine aus ``test_item_person``, Geräte-Fakes aus ``test_item_device__save_load_adapter``,
Test-Verbindung und Test-Bus aus ``test_item_floor__service``.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any

import pytest

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import ErrorRule
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.device import DeviceMemberKey, SaveLoadAdapterDevice
from custom_components.device_manager.python.items.person import SaveLoadAdapterPerson
from custom_components.device_manager.python.items.person.item_person__api import ApiPerson
from custom_components.device_manager.python.items.person.item_person__listener import ListenerPerson
from custom_components.device_manager.python.items.person.item_person__service import ServicePerson
from custom_components.device_manager.python.items.person.item_person__sync import SyncPerson
from tests.python.items.device.test_item_device__save_load_adapter import HUE, ConfigEntriesTest, DeviceRegistryTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest, EventBusTest
from tests.python.items.person.test_item_person import ANNA, StateMachineTest, StateTest

PERSONS = EnumSourceFileSection.PERSONS
DEVICES = EnumSourceFileSection.DEVICES


class Setup:
    """Person ``p_anna`` in HA; Gerät ``hue1`` gehört ihr."""

    def __init__(self,
                 source_file: SourceFile,
                 states: list[StateTest] | None = None,
                 started: bool = True) -> None:
        self.source_file = source_file
        self.states = StateMachineTest([ANNA] if states is None else states)
        self.started = started
        self.notified = 0
        self.persons = SaveLoadAdapterPerson(states=self.states,
                                             is_started=lambda: self.started,
                                             source_file=source_file)
        self.devices = SaveLoadAdapterDevice(device_registry=DeviceRegistryTest([HUE]),
                                             config_entries=ConfigEntriesTest(),
                                             config_entry_id="dm_entry",
                                             source_file=source_file,
                                             conflict_guard=ConflictGuard(limit=5, window_seconds=30))
        self.sync = SyncPerson(save_load_adapter_person=self.persons,
                               save_load_adapter_device=self.devices)
        self.service = ServicePerson(lock=asyncio.Lock(),
                                     syncs=(self.sync,),
                                     notify_updated=self._notify,
                                     save_load_adapter_person=self.persons,
                                     save_load_adapter_device=self.devices)
        source_file.set_values(DEVICES, "hue1", {"person_id": "p_anna"})

    def person_of_hue(self) -> str | None:
        return self.devices.load("hue1").get(DeviceMemberKey.PERSON_ID)

    def _notify(self) -> None:
        self.notified += 1


async def test_update_sets_and_clears_values(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update("p_anna", {"color": "red", "own_icon": "mdi:star"})
    assert source_file.entry(PERSONS, "p_anna") == {"color": "red", "own_icon": "mdi:star"}
    await setup.service.update("p_anna", {"color": "", "own_icon": None})
    assert source_file.entry(PERSONS, "p_anna") is None
    assert setup.notified == 2


async def test_update_for_person_not_yet_shown_survives_sync(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.handle_changed("p_anna")
    await setup.service.update("p_new", {"color": "blue"})
    assert source_file.entry(PERSONS, "p_new") == {"color": "blue"}


async def test_update_with_unknown_key_changes_nothing(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    with pytest.raises(ErrorRule) as info:
        await setup.service.update("p_anna", {"color": "red", "name": "Anne"})
    assert info.value.code == "key_invalid"
    assert source_file.entry(PERSONS, "p_anna") is None
    assert setup.notified == 0


async def test_handle_removed_clears_devices_and_entry(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(PERSONS, "p_anna", {"color": "red"})
    setup.states.states = []
    await setup.service.handle_removed("p_anna")
    assert setup.person_of_hue() is None
    assert source_file.entry(PERSONS, "p_anna") is None


async def test_sync_discards_unknown_once_when_ready(source_file: SourceFile) -> None:
    setup = Setup(source_file, states=[StateTest("person.ben")])
    source_file.set_values(PERSONS, "p_anna", {"color": "red"})
    await setup.sync.run()
    assert setup.person_of_hue() is None
    assert setup.persons.stored_ids() == []
    source_file.set_values(PERSONS, "p_later", {"color": "red"})
    await setup.sync.run()
    assert setup.persons.stored_ids() == ["p_later"]


@pytest.mark.parametrize(("started", "states"), [(False, [StateTest("person.ben")]),
                                                 (True, [])])
async def test_sync_waits_for_start_and_visible_persons(source_file: SourceFile,
                                                        started: bool,
                                                        states: list[StateTest]) -> None:
    setup = Setup(source_file, states=states, started=started)
    source_file.set_values(PERSONS, "p_anna", {"color": "red"})
    await setup.sync.run()
    assert setup.person_of_hue() == "p_anna"
    assert setup.persons.stored_ids() == ["p_anna"]


async def test_api_update_translates_icon_and_keeps_missing(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(PERSONS, "p_anna", {"color": "red"})
    connection = ConnectionTest()
    await ApiPerson(service_person=setup.service).update(connection, {"id": 1, "person_id": "p_anna",
                                                                      "icon": "mdi:star"})
    assert connection.results == [(1, None)]
    assert source_file.entry(PERSONS, "p_anna") == {"color": "red", "own_icon": "mdi:star"}


def test_api_commands() -> None:
    assert [name for name, _, _ in api_commands(ApiPerson)] == ["person/update"]


async def test_listener_reacts_to_persons_only(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    bus = EventBusTest()
    tasks: list[asyncio.Task[None]] = []

    def create_task(coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task
    listener = ListenerPerson(create_task=create_task,
                              bus=bus,
                              service_person=setup.service)
    listener.start()
    away = StateTest("person.anna", {**ANNA.attributes, "state": "not_home"})
    renamed = StateTest("person.anna", {**ANNA.attributes, "friendly_name": "Anne"})
    bus.fire("state_changed", {"entity_id": "light.x", "old_state": None, "new_state": None})
    bus.fire("state_changed", {"entity_id": "person.anna", "old_state": ANNA, "new_state": away})
    bus.fire("state_changed", {"entity_id": "person.anna", "old_state": ANNA, "new_state": renamed})
    await asyncio.gather(*tasks)
    assert setup.notified == 1
    assert setup.person_of_hue() == "p_anna"
    bus.fire("state_changed", {"entity_id": "person.anna", "old_state": ANNA, "new_state": None})
    await asyncio.gather(*tasks)
    assert setup.person_of_hue() is None
    listener.stop()
    assert not bus.listeners
