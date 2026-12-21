"""Jedes Item hat einen eigenen ``ITEM_NAME``; jeder SaveLoadAdapter kennt seine Item-Klasse (3.1, 3.4)."""

from typing import Any

from custom_components.device_manager.python.framework.save_load_adapter import SaveLoadAdapter
from custom_components.device_manager.python.items.area import SaveLoadAdapterArea, SaveLoadAdapterSubArea
from custom_components.device_manager.python.items.category import SaveLoadAdapterCategory
from custom_components.device_manager.python.items.device import SaveLoadAdapterDevice
from custom_components.device_manager.python.items.entity import SaveLoadAdapterEntity
from custom_components.device_manager.python.items.floor import SaveLoadAdapterFloor
from custom_components.device_manager.python.items.label import SaveLoadAdapterLabel
from custom_components.device_manager.python.items.person import SaveLoadAdapterPerson
from custom_components.device_manager.python.items.settings import SaveLoadAdapterSettings

ADAPTERS: list[type[SaveLoadAdapter[Any]]] = [SaveLoadAdapterArea,
                                              SaveLoadAdapterSubArea,
                                              SaveLoadAdapterCategory,
                                              SaveLoadAdapterDevice,
                                              SaveLoadAdapterEntity,
                                              SaveLoadAdapterFloor,
                                              SaveLoadAdapterLabel,
                                              SaveLoadAdapterPerson,
                                              SaveLoadAdapterSettings]


def test_every_item_has_its_own_name() -> None:
    names = [adapter._item_class.ITEM_NAME for adapter in ADAPTERS]
    assert all(names)
    assert len(set(names)) == len(names)


def test_every_adapter_knows_its_item_class() -> None:
    assert [adapter._item_class.__name__ for adapter in ADAPTERS] == ["ItemArea",
                                                                      "ItemSubArea",
                                                                      "ItemCategory",
                                                                      "ItemDevice",
                                                                      "ItemEntity",
                                                                      "ItemFloor",
                                                                      "ItemLabel",
                                                                      "ItemPerson",
                                                                      "ItemSettings"]
