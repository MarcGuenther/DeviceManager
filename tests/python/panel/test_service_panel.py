"""Tests für ServicePanel und ApiPanel."""

import asyncio
from typing import Any

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.area import SaveLoadAdapterArea, SaveLoadAdapterSubArea
from custom_components.device_manager.python.items.category import SaveLoadAdapterCategory
from custom_components.device_manager.python.items.device import SaveLoadAdapterDevice
from custom_components.device_manager.python.items.entity import SaveLoadAdapterEntity
from custom_components.device_manager.python.items.floor import SaveLoadAdapterFloor
from custom_components.device_manager.python.items.label import SaveLoadAdapterLabel
from custom_components.device_manager.python.items.person import SaveLoadAdapterPerson
from custom_components.device_manager.python.items.settings import SaveLoadAdapterSettings
from custom_components.device_manager.python.panel.api_panel import ApiPanel
from custom_components.device_manager.python.panel.service_panel import ServicePanel
from tests.python.items.area.test_item_area import AreaEntryTest, AreaRegistryTest
from tests.python.items.device.test_item_device__save_load_adapter import (HUE,
                                                                           OWN,
                                                                           ConfigEntriesTest,
                                                                           DeviceEntryTest,
                                                                           DeviceRegistryTest)
from tests.python.items.entity.test_item_entity__save_load_adapter import EntityEntryTest, EntityRegistryTest
from tests.python.items.floor.test_item_floor import FloorEntryTest, FloorRegistryTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest
from tests.python.items.label.test_item_label import LabelEntryTest, LabelRegistryTest
from tests.python.items.person.test_item_person import StateMachineTest, StateTest

SECTION = EnumSourceFileSection


async def _integration_names(domains: set[str]) -> dict[str, str]:
    return {domain: domain.capitalize() for domain in domains}


def _service(source_file: SourceFile) -> ServicePanel:
    """Kategorien „Licht“ > „Decke“, Unterbereich „Bett“ (Label-Modus), Gerät ``hue1`` mit Entität."""
    source_file.set_values(SECTION.SETTINGS, "main", {"subarea_mode": "label", "category_labels": True,
                                                      "category_color": "blue", "subarea_color": "green"})
    source_file.set_values(SECTION.CATEGORIES, "licht", {"name": "Licht", "icon": "mdi:lamp", "parent_id": None,
                                                         "position": 1, "ha_label": False})
    source_file.set_values(SECTION.CATEGORIES, "decke", {"name": "Decke", "icon": "mdi:ceiling", "parent_id": "licht",
                                                         "position": 0, "ha_label": True})
    source_file.set_values(SECTION.CATEGORIES, "geraete", {"name": "Geräte", "icon": "mdi:devices",
                                                           "parent_id": None, "position": 0})
    source_file.set_values(SECTION.SUB_AREAS, "s1", {"parent_id": "schlaf", "name": "Bett", "ha_area_id": None})
    source_file.set_values(SECTION.MANAGED_LABELS, "bett", {"managed_kind": "sub_area", "managed_target_id": "s1",
                                                            "created": True})
    source_file.set_values(SECTION.DEVICES, "hue1", {"category_id": "decke", "sub_area_id": "s1",
                                                     "model": {"value": "Bloom", "original": "LCT001"}})
    source_file.set_values(SECTION.ENTITIES, "r1", {"device_pinned": True,
                                                    "device_id": {"value": "hue1", "original": "plug1"}})
    guard = ConflictGuard(limit=5, window_seconds=30)
    plug = DeviceEntryTest("plug1", config_entry_id="hue_entry", entry_type="service")
    devices = DeviceRegistryTest([HUE, OWN, plug])
    devices.entries["hue1"] = DeviceEntryTest("hue1", name="Lampe", area_id="schlaf", labels={"licht", "bett"},
                                              config_entry_id="hue_entry", model="Bloom")
    entities = EntityRegistryTest([EntityEntryTest("r1", "sensor.temp", original_name="Temperatur",
                                                   labels={"bett"}, device_id="hue1"),
                                   EntityEntryTest("r2", "sensor.frei")])
    labels = LabelRegistryTest([LabelEntryTest("licht", "Licht"), LabelEntryTest("bett", "Schlafzimmer · Bett")])
    return ServicePanel(lock=asyncio.Lock(),
                        save_load_adapter_device=SaveLoadAdapterDevice(device_registry=devices,
                                                                       config_entries=ConfigEntriesTest(),
                                                                       config_entry_id="dm_entry",
                                                                       source_file=source_file,
                                                                       conflict_guard=guard),
                        save_load_adapter_entity=SaveLoadAdapterEntity(entity_registry=entities,
                                                                       source_file=source_file,
                                                                       conflict_guard=guard),
                        save_load_adapter_category=SaveLoadAdapterCategory(source_file=source_file),
                        save_load_adapter_area=SaveLoadAdapterArea(
                            area_registry=AreaRegistryTest([AreaEntryTest("schlaf", "Schlafzimmer", floor_id="og")])),
                        save_load_adapter_sub_area=SaveLoadAdapterSubArea(source_file=source_file),
                        save_load_adapter_floor=SaveLoadAdapterFloor(
                            floor_registry=FloorRegistryTest([FloorEntryTest("og", "OG", level=1),
                                                              FloorEntryTest("eg", "EG", level=0)])),
                        save_load_adapter_label=SaveLoadAdapterLabel(label_registry=labels,
                                                                     source_file=source_file),
                        save_load_adapter_person=SaveLoadAdapterPerson(
                            states=StateMachineTest([StateTest("person.marc", {"id": "p_marc",
                                                                               "friendly_name": "Marc"})]),
                            is_started=lambda: True,
                            source_file=source_file),
                        save_load_adapter_settings=SaveLoadAdapterSettings(source_file=source_file),
                        conflict_guard=guard,
                        version="0.17.31",
                        integration_names=_integration_names)


async def test_build_has_todays_structure(source_file: SourceFile) -> None:
    data: Any = await _service(source_file).build()
    assert sorted(data) == ["areas", "categories", "devices", "entities", "floors", "labels", "persons",
                            "settings", "version"]
    assert [(c["id"], c["labeled"], c["as_label"], c["label_color"]) for c in data["categories"]] == [
        ("geraete", True, True, "blue"), ("licht", False, False, None), ("decke", True, True, "blue")]
    assert data["categories"][1]["offer"] == {"areas": None, "labels": None, "persons": None}
    [device] = [device for device in data["devices"] if device["id"] == "hue1"]
    assert (device["name"], device["area_id"], device["labels"], device["integration_name"]) == (
        "Lampe", "s1", ["licht"], "Hue")
    assert (device["overridden"], device["info_original"], device["info"]["model"]) == (
        ["model"], {"model": "LCT001"}, "Bloom")
    assert data["entities"] == [{"moved": True, "moved_from": "plug1", "id": "sensor.temp", "device_id": "hue1",
                                 "name": "Temperatur", "icon": None, "category": None, "disabled": False,
                                 "hidden": False, "labels": []}]
    assert [(a["id"], a["virtual"], a.get("label_id"), a["label_color"]) for a in data["areas"]] == [
        ("schlaf", False, None, None), ("s1", True, "bett", "green")]
    assert data["areas"][1]["name"] == "Schlafzimmer · Bett"
    assert [label["id"] for label in data["labels"]] == ["licht"]
    assert [floor["id"] for floor in data["floors"]] == ["eg", "og"]
    assert data["persons"][0]["name"] == "Marc"
    assert data["settings"]["subarea_mode"] == "label"


async def test_overview_lists_overrides_merges_and_pinned(source_file: SourceFile) -> None:
    service = _service(source_file)
    source_file.set_values(SECTION.DEVICES, "plug1", {"merged_into_id": "own1"})
    source_file.set_values(SECTION.ENTITIES, "r1", {"entity_category": {"value": "diagnostic", "original": None}})
    source_file.set_values(SECTION.ENTITIES, "r2", {"entity_category": {"value": "config", "original": None}})
    data: Any = await service.overview()
    assert data["status"] == {"active": True, "devices": 2, "entities": 2, "merges": 1, "originals": 4,
                              "given_up": []}
    assert [row["device_id"] for row in data["devices"]] == ["own1", "hue1"]
    own, hue = data["devices"]
    assert hue["changes"] == [{"attr": "model", "desired": "Bloom", "current": "Bloom", "original": "LCT001",
                               "original_known": True, "applied": True}]
    [temp] = hue["entities"]  # verschoben und Kategorie geändert: eine Zeile
    assert (temp["entity_id"], temp["merged"]) == ("sensor.temp", False)
    assert (temp["device"]["original"], temp["device"]["desired"], temp["device"]["applied"]) == ("plug1", "hue1", True)
    assert (temp["category"]["original"], temp["category"]["desired"], temp["category"]["applied"]) == (
        None, "diagnostic", False)
    assert (own["sources"], own["own"]) == (["plug1"], True)
    assert data["empty"] == [{"device_id": "plug1", "target_id": "own1"}]
    assert [row["registry_id"] for row in data["entities"]] == ["r2"]
    assert data["names"]["plug1"] == {"name": "(ohne Namen)", "exists": True}


async def test_configuration_url_is_an_info(source_file: SourceFile) -> None:
    service = _service(source_file)
    source_file.set_values(SECTION.DEVICES, "hue1", {"configuration_url": {"value": "http://neu.local",
                                                                           "original": None}})
    data: Any = await service.build()
    [device] = [device for device in data["devices"] if device["id"] == "hue1"]
    assert device["info"]["configuration_url"] == "http://neu.local"
    assert device["overridden"] == ["configuration_url", "model"]
    overview: Any = await service.overview()
    [hue] = [row for row in overview["devices"] if row["device_id"] == "hue1"]
    assert "configuration_url" in [change["attr"] for change in hue["changes"]]


async def test_entry_type_of_device(source_file: SourceFile) -> None:
    service = _service(source_file)
    data: Any = await service.build()
    assert {device["id"]: device["entry_type"] for device in data["devices"]} == {
        "hue1": None, "own1": None, "plug1": "service"}


async def test_api_answers_with_data(source_file: SourceFile) -> None:
    connection = ConnectionTest()
    api = ApiPanel(service_panel=_service(source_file))
    await api.data(connection, {"id": 1})
    await api.overview(connection, {"id": 2})
    [(msg_id, data), (overview_id, _)] = connection.results
    assert (msg_id, overview_id) == (1, 2)
    assert isinstance(data, dict) and data["version"] == "0.17.31"
    assert sorted(name for name, _, _ in api_commands(ApiPanel)) == ["data", "overrides/overview"]
