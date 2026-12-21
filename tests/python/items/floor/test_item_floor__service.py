"""Tests für ServiceFloor, ApiFloor und ListenerFloor (Class Scheme.md, 2.6).

Test-FloorRegistry aus ``test_item_floor``; ein Test-Bus erfüllt ``EventBus``.
"""

import asyncio
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass
from typing import Any

import pytest

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.converter import JsonValueType
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule
from custom_components.device_manager.python.framework.ha import Event
from custom_components.device_manager.python.items.floor import FloorMemberKey, SaveLoadAdapterFloor
from custom_components.device_manager.python.items.floor.item_floor__api import ApiFloor
from custom_components.device_manager.python.items.floor.item_floor__listener import ListenerFloor
from custom_components.device_manager.python.items.floor.item_floor__service import ServiceFloor
from tests.python.items.floor.test_item_floor import FloorEntryTest, FloorRegistryTest

EG = FloorEntryTest("eg", "Erdgeschoss", "mdi:home-floor-0", 0)
OG = FloorEntryTest("og", "Obergeschoss")


class Setup:
    """Registry, Service und ein Protokoll der Rahmen-Läufe."""

    def __init__(self) -> None:
        self.registry = FloorRegistryTest([EG, OG])
        self.notified = 0
        self.service = ServiceFloor(lock=asyncio.Lock(),
                                    syncs=(),
                                    notify_updated=self._notify,
                                    save_load_adapter_floor=SaveLoadAdapterFloor(floor_registry=self.registry))

    def _notify(self) -> None:
        self.notified += 1


async def test_create_with_used_name_gets_counter() -> None:
    setup = Setup()
    floor = await setup.service.create(name="obergeschoss", icon=None, level=1)
    assert floor.get(FloorMemberKey.NAME) == "obergeschoss (2)"
    assert setup.notified == 1


async def test_update_sets_values_and_counts_only_other_floors() -> None:
    setup = Setup()
    await setup.service.update("og", {"name": "Obergeschoss", "icon": "mdi:stairs", "level": 1})
    assert setup.registry.floors["og"] == FloorEntryTest("og", "Obergeschoss", "mdi:stairs", 1)
    await setup.service.update("og", {"name": "Erdgeschoss"})
    assert setup.registry.floors["og"].name == "Erdgeschoss (2)"


async def test_update_with_unknown_key_changes_nothing() -> None:
    setup = Setup()
    with pytest.raises(ErrorRule) as info:
        await setup.service.update("og", {"level": 3, "color": "red"})
    assert info.value.code == "key_invalid"
    assert setup.registry.floors["og"] == OG
    assert setup.notified == 0


async def test_delete_removes_floor() -> None:
    setup = Setup()
    await setup.service.delete("og")
    assert "og" not in setup.registry.floors
    with pytest.raises(ErrorNotFound):
        await setup.service.delete("og")


async def test_handle_changed_runs_frame_only() -> None:
    setup = Setup()
    await setup.service.handle_changed("eg")
    assert setup.notified == 1
    assert setup.registry.updates == []


class ConnectionTest:
    def __init__(self) -> None:
        self.results: list[tuple[int, JsonValueType]] = []
        self.errors: list[tuple[int, str, str]] = []

    def send_result(self,
                    msg_id: int,
                    result: JsonValueType) -> None:
        self.results.append((msg_id, result))

    def send_error(self,
                   msg_id: int,
                   code: str,
                   message: str) -> None:
        self.errors.append((msg_id, code, message))


async def test_api_create_answers_with_floor_id() -> None:
    connection = ConnectionTest()
    await ApiFloor(service_floor=Setup().service).create(connection, {"id": 1, "name": "Keller", "level": -1})
    assert connection.results == [(1, {"floor_id": "keller"})]


async def test_api_update_and_delete_answer_error_code() -> None:
    connection = ConnectionTest()
    api = ApiFloor(service_floor=Setup().service)
    await api.update(connection, {"id": 2, "floor_id": "og", "values": {"name": ""}})
    await api.delete(connection, {"id": 3, "floor_id": "gone"})
    assert [(msg_id, code) for msg_id, code, _ in connection.errors] == [(2, "name_empty"), (3, "not_found")]


def test_api_commands() -> None:
    assert sorted(name for name, _, _ in api_commands(ApiFloor)) == ["floor/create", "floor/delete", "floor/update"]


@dataclass(frozen=True)
class EventTest:
    data: Mapping[str, Any]


class EventBusTest:
    """Merkt sich die Listener je Event; ``fire`` ruft sie auf."""

    def __init__(self) -> None:
        self.listeners: dict[str, Callable[[Event], None]] = {}

    def async_listen(self,
                     event_type: str,
                     listener: Callable[[Event], None]) -> Callable[[], None]:
        self.listeners[event_type] = listener

        def unsubscribe() -> None:
            del self.listeners[event_type]
        return unsubscribe

    def fire(self,
             event_type: str,
             data: Mapping[str, Any]) -> None:
        self.listeners[event_type](EventTest(data))


async def test_listener_calls_handle_changed_and_ignores_reorder() -> None:
    setup = Setup()
    bus = EventBusTest()
    tasks: list[asyncio.Task[None]] = []

    def create_task(coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task
    listener = ListenerFloor(create_task=create_task,
                             bus=bus,
                             service_floor=setup.service)
    listener.start()
    bus.fire("floor_registry_updated", {"action": "update", "floor_id": "eg"})
    bus.fire("floor_registry_updated", {"action": "reorder"})
    await asyncio.gather(*tasks)
    assert setup.notified == 1
    listener.stop()
    assert not bus.listeners
