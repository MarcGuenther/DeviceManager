"""Tests für ServiceArea, SyncArea, ApiArea und ListenerArea.

Test-Registries aus ``test_item_area``, ``test_item_floor`` und ``test_item_device__save_load_adapter``,
Test-Verbindung und Test-Bus aus ``test_item_floor__service``.
"""

import asyncio
from collections.abc import Coroutine
from dataclasses import replace
from typing import Any

import pytest

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRelation, ErrorRule
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.area import (SaveLoadAdapterArea,
                                                                SaveLoadAdapterSubArea,
                                                                SubAreaMemberKey)
from custom_components.device_manager.python.items.area.item_area__api import ApiArea
from custom_components.device_manager.python.items.area.item_area__listener import ListenerArea
from custom_components.device_manager.python.items.area.item_area__service import ServiceArea
from custom_components.device_manager.python.items.area.item_area__sync import SyncArea
from custom_components.device_manager.python.items.device import DeviceMemberKey, SaveLoadAdapterDevice
from custom_components.device_manager.python.items.floor import SaveLoadAdapterFloor
from custom_components.device_manager.python.items.settings import SaveLoadAdapterSettings
from tests.python.items.area.test_item_area import AreaEntryTest, AreaRegistryTest
from tests.python.items.device.test_item_device__save_load_adapter import HUE, ConfigEntriesTest, DeviceRegistryTest
from tests.python.items.floor.test_item_floor import FloorEntryTest, FloorRegistryTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest, EventBusTest

S = SubAreaMemberKey
SCHLAF = AreaEntryTest("schlaf", "Schlafzimmer", "mdi:bed", "og")
KUECHE = AreaEntryTest("kueche", "Küche", "mdi:stove", "eg")


class Setup:
    """Bereiche Schlafzimmer (OG) und Küche (EG); Gerät ``hue1`` steht im Schlafzimmer."""

    def __init__(self,
                 source_file: SourceFile,
                 mode: str = "prefixed") -> None:
        self.source_file = source_file
        self.set_mode(mode)
        self.areas = AreaRegistryTest([SCHLAF, KUECHE])
        self.devices = DeviceRegistryTest([replace(HUE, area_id="schlaf")])
        self.area_adapter = SaveLoadAdapterArea(area_registry=self.areas)
        self.sub_adapter = SaveLoadAdapterSubArea(source_file=source_file)
        self.device_adapter = SaveLoadAdapterDevice(device_registry=self.devices,
                                                    config_entries=ConfigEntriesTest(),
                                                    config_entry_id="dm_entry",
                                                    source_file=source_file,
                                                    conflict_guard=ConflictGuard(limit=5, window_seconds=30))
        settings = SaveLoadAdapterSettings(source_file=source_file)
        self.sync = SyncArea(save_load_adapter_area=self.area_adapter,
                             save_load_adapter_sub_area=self.sub_adapter,
                             save_load_adapter_device=self.device_adapter,
                             save_load_adapter_settings=settings)
        floors = FloorRegistryTest([FloorEntryTest("eg", "Erdgeschoss"), FloorEntryTest("og", "Obergeschoss")])
        self.service = ServiceArea(lock=asyncio.Lock(),
                                   syncs=(self.sync,),
                                   notify_updated=lambda: None,
                                   save_load_adapter_area=self.area_adapter,
                                   save_load_adapter_sub_area=self.sub_adapter,
                                   save_load_adapter_floor=SaveLoadAdapterFloor(floor_registry=floors),
                                   save_load_adapter_device=self.device_adapter,
                                   save_load_adapter_settings=settings)

    def set_mode(self, mode: str) -> None:
        self.source_file.set_values(EnumSourceFileSection.SETTINGS, "main", {"subarea_mode": mode})

    def names(self) -> set[str]:
        return {area.name for area in self.areas.areas.values()}

    def hue_area(self) -> str | None:
        return self.devices.entries["hue1"].area_id

    def hue_sub(self) -> str | None:
        return self.device_adapter.load("hue1").get(DeviceMemberKey.SUB_AREA_ID)

    async def bett_with_hue(self) -> str:
        """Unterbereich „Bett“ im Schlafzimmer, ``hue1`` gehört dazu."""
        sub_id = (await self.service.create_sub(parent_id="schlaf", name="Bett", icon="mdi:bed-king",
                                                color=None)).id
        self.source_file.set_values(EnumSourceFileSection.DEVICES, "hue1", {"sub_area_id": sub_id})
        await self.service.handle_changed("kueche")
        return sub_id


async def test_create_checks_floor_and_counts_names(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    with pytest.raises(ErrorNotFound):
        await setup.service.create(name="Bad", icon=None, floor_id="keller")
    area = await setup.service.create(name="küche", icon="", floor_id="")
    assert setup.areas.areas[area.id] == AreaEntryTest(area.id, "küche 2", None, None)


async def test_create_sub_gets_prefixed_area_and_device_moves(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    sub_area = setup.sub_adapter.load(sub_id)
    ha_area = setup.areas.areas[str(sub_area.get(S.HA_AREA_ID))]
    assert (ha_area.name, ha_area.icon, ha_area.floor_id) == ("Schlafzimmer · Bett", "mdi:bed-king", "og")
    assert sub_area.get(S.HA_NAME) == "Schlafzimmer · Bett"
    assert setup.hue_area() == ha_area.id


async def test_label_mode_keeps_device_in_main_area(source_file: SourceFile) -> None:
    setup = Setup(source_file, "label")
    sub_id = await setup.bett_with_hue()
    assert not setup.sub_adapter.load(sub_id).is_area
    assert setup.names() == {"Schlafzimmer", "Küche"}
    assert setup.hue_area() == "schlaf"


async def test_mode_change_removes_and_recreates_ha_area(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    setup.set_mode("label")
    await setup.sync.run()
    assert setup.names() == {"Schlafzimmer", "Küche"}
    assert setup.hue_area() == "schlaf"
    assert setup.hue_sub() == sub_id
    setup.set_mode("own_name")
    await setup.sync.run()
    assert setup.names() == {"Schlafzimmer", "Küche", "Bett"}
    assert setup.areas.areas[str(setup.hue_area())].name == "Bett"


async def test_update_main_renames_sub_areas_and_moves_floor(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.bett_with_hue()
    await setup.service.update("schlaf", {"name": "Schlafraum", "floor_id": "eg"})
    ha_area = setup.areas.areas[str(setup.hue_area())]
    assert (ha_area.name, ha_area.floor_id) == ("Schlafraum · Bett", "eg")


async def test_update_rejects_sub_area_and_unknown_key(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.bett_with_hue()
    with pytest.raises(ErrorRule) as info:
        await setup.service.update(str(setup.hue_area()), {"icon": None})
    assert info.value.code == "invalid_parent"
    with pytest.raises(ErrorRule) as info:
        await setup.service.update("schlaf", {"color": "red"})
    assert info.value.code == "key_invalid"


async def test_update_sub_renames_ha_area(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    await setup.service.update_sub(sub_id, {"name": "Bett links", "color": "red"})
    assert setup.areas.areas[str(setup.hue_area())].name == "Schlafzimmer · Bett links"
    assert setup.sub_adapter.load(sub_id).get(S.COLOR) == "red"


async def test_move_main_into_sub_takes_its_devices(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.devices.entries["hue1"] = replace(setup.devices.entries["hue1"], area_id="kueche")
    await setup.service.move("kueche", "schlaf", {})
    [sub_area] = setup.sub_adapter.load_children("schlaf")
    assert sub_area.get(S.HA_AREA_ID) == "kueche"
    assert setup.areas.areas["kueche"].name == "Schlafzimmer · Küche"
    assert setup.areas.areas["kueche"].floor_id == "og"
    assert setup.hue_sub() == sub_area.id


async def test_move_main_with_children_or_into_itself_is_rejected(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.bett_with_hue()
    with pytest.raises(ErrorRelation) as relation_info:
        await setup.service.move("schlaf", "kueche", {})
    assert relation_info.value.code == "invalid_parent"
    with pytest.raises(ErrorRule) as rule_info:
        await setup.service.move("kueche", "kueche", {})
    assert rule_info.value.code == "invalid_parent"


async def test_move_sub_to_top_keeps_floor_unless_given(source_file: SourceFile) -> None:
    setup = Setup(source_file, "label")
    sub_id = await setup.bett_with_hue()
    await setup.service.move(sub_id, None, {})
    assert setup.areas.areas["bett"].floor_id == "og"
    assert setup.hue_area() == "bett"
    assert setup.hue_sub() is None
    assert not setup.sub_adapter.exists(sub_id)
    await setup.service.move("bett", None, {"floor_id": None})
    assert setup.areas.areas["bett"].floor_id is None


async def test_move_sub_to_other_main(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    await setup.service.move(sub_id, "kueche", {})
    ha_area = setup.areas.areas[str(setup.hue_area())]
    assert (ha_area.name, ha_area.floor_id) == ("Küche · Bett", "eg")


async def test_delete_keeps_sub_as_main_area(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    ha_area_id = str(setup.hue_area())
    await setup.service.delete("schlaf", False)
    assert setup.areas.areas[ha_area_id].name == "Bett"
    assert not setup.sub_adapter.exists(sub_id)
    assert setup.hue_sub() is None


async def test_delete_sub_moves_devices_to_main(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    await setup.service.delete_sub(sub_id)
    assert setup.names() == {"Schlafzimmer", "Küche"}
    assert setup.hue_area() == "schlaf"
    assert setup.hue_sub() is None


async def test_handle_changed_takes_rename_from_ha(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    ha_area_id = str(setup.hue_area())
    setup.areas.async_update(ha_area_id, floor_id="og", name="Schlafzimmer · Kissen")
    await setup.service.handle_changed(ha_area_id)
    assert setup.sub_adapter.load(sub_id).get(S.NAME) == "Kissen"
    setup.areas.async_update(ha_area_id, floor_id="og", name="Gästebett")
    await setup.service.handle_changed(ha_area_id)
    assert not setup.sub_adapter.exists(sub_id)
    assert setup.areas.areas[ha_area_id].name == "Gästebett"


async def test_handle_removed_main_keeps_ha_areas_of_subs(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    setup.areas.async_delete("schlaf")
    await setup.service.handle_removed("schlaf")
    assert not setup.sub_adapter.exists(sub_id)
    assert "Schlafzimmer · Bett" in setup.names()
    assert setup.hue_sub() is None


async def test_sync_cleans_up_sub_without_main(source_file: SourceFile) -> None:
    setup = Setup(source_file, "label")
    sub_id = await setup.bett_with_hue()
    del setup.areas.areas["schlaf"]
    await setup.sync.run()
    assert not setup.sub_adapter.exists(sub_id)
    assert setup.hue_sub() is None


async def test_sync_swaps_names_in_two_steps(source_file: SourceFile) -> None:
    setup = Setup(source_file, "own_name")
    first = await setup.service.create_sub(parent_id="schlaf", name="A", icon=None, color=None)
    second = await setup.service.create_sub(parent_id="schlaf", name="B", icon=None, color=None)
    sections = EnumSourceFileSection.SUB_AREAS
    source_file.set_values(sections, first.id, {"name": "B"})
    source_file.set_values(sections, second.id, {"name": "A"})
    await setup.sync.run()
    assert {setup.areas.areas[str(setup.sub_adapter.load(sub.id).get(S.HA_AREA_ID))].name
            for sub in (first, second)} == {"A", "B"}
    assert setup.areas.areas[str(setup.sub_adapter.load(first.id).get(S.HA_AREA_ID))].name == "B"
    await setup.sync.run()
    assert setup.names() == {"Schlafzimmer", "Küche", "A", "B"}


async def test_existing_sub_area_keeps_name_and_next_moves_up(source_file: SourceFile) -> None:
    """„Küche“ steht in der festen Reihenfolge vor „Schlafzimmer“, kommt aber später dazu."""
    setup = Setup(source_file, "own_name")
    first = await setup.service.create_sub(parent_id="schlaf", name="Nische", icon=None, color=None)
    second = await setup.service.create_sub(parent_id="kueche", name="Nische", icon=None, color=None)

    def name(sub_area_id: str) -> str:
        return setup.areas.areas[str(setup.sub_adapter.load(sub_area_id).get(S.HA_AREA_ID))].name

    assert (name(first.id), name(second.id)) == ("Nische", "Nische 2")
    await setup.sync.run()
    assert (name(first.id), name(second.id)) == ("Nische", "Nische 2")
    await setup.service.delete_sub(first.id)
    assert name(second.id) == "Nische"


async def test_api_translates_today_format(source_file: SourceFile) -> None:
    setup = Setup(source_file, "label")
    connection = ConnectionTest()
    api = ApiArea(service_area=setup.service)
    await api.create_sub(connection, {"id": 1, "parent_id": "schlaf", "name": "Bett"})
    [sub_area] = setup.sub_adapter.load_children("schlaf")
    await api.update_sub(connection, {"id": 2, "area_id": sub_area.id, "color": "red"})
    await api.move(connection, {"id": 3, "area_id": "kueche", "parent_id": None, "floor_id": None})
    await api.update(connection, {"id": 4, "area_id": "gone", "name": "X"})
    assert connection.results == [(1, {"area_id": sub_area.id}), (2, None), (3, None)]
    assert setup.sub_adapter.load(sub_area.id).get(S.COLOR) == "red"
    assert setup.areas.areas["kueche"].floor_id is None
    assert [code for _, code, _ in connection.errors] == ["not_found"]


def test_api_commands() -> None:
    assert sorted(name for name, _, _ in api_commands(ApiArea)) == ["area/create", "area/create_sub",
                                                                    "area/delete", "area/delete_sub",
                                                                    "area/move", "area/update",
                                                                    "area/update_sub"]


async def test_listener_routes_remove_and_ignores_reorder(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    sub_id = await setup.bett_with_hue()
    bus = EventBusTest()
    tasks: list[asyncio.Task[None]] = []

    def create_task(coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task
    listener = ListenerArea(create_task=create_task,
                            bus=bus,
                            service_area=setup.service)
    listener.start()
    ha_area_id = str(setup.hue_area())
    setup.areas.async_delete(ha_area_id)
    bus.fire("area_registry_updated", {"action": "reorder"})
    bus.fire("area_registry_updated", {"action": "remove", "area_id": ha_area_id})
    await asyncio.gather(*tasks)
    assert not setup.sub_adapter.exists(sub_id)
    listener.stop()
    assert not bus.listeners
