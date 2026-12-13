"""Tests für MigrationVersion2 (Class Scheme.md, 3.9.1) mit Beispieldateien aus ``tests/fixtures``."""

import copy
import json
from pathlib import Path

import pytest

from custom_components.device_manager.framework.converter import JsonValueType
from custom_components.device_manager.framework.source import MigrationVersion2, SourceFile
from custom_components.device_manager.items.category import CategoryMemberKey
from custom_components.device_manager.items.category.item_category__save_load_adapter import SaveLoadAdapterCategory
from tests.framework.source.test_source_file import StoreTest
from tests.items.area.test_item_area import AreaEntryTest, AreaRegistryTest
from tests.items.device.test_item_device__save_load_adapter import DeviceEntryTest, DeviceRegistryTest

_FIXTURES = Path(__file__).resolve().parent.parent.parent / "fixtures"


def _fixture(name: str) -> dict[str, JsonValueType]:
    data: dict[str, JsonValueType] = json.loads((_FIXTURES / name).read_text(encoding="utf-8"))
    return data


def _old_data(name: str) -> dict[str, JsonValueType]:
    """Feld ``data`` einer Datei, wie HAs ``Store`` sie ablegt."""
    data = _fixture(name)["data"]
    assert isinstance(data, dict)
    return data


def _migration() -> MigrationVersion2:
    devices = DeviceRegistryTest([DeviceEntryTest("lamp", area_id="schlaf_bett"),
                                  DeviceEntryTest("tv", area_id="wohnen")])
    areas = AreaRegistryTest([AreaEntryTest("schlaf", "Schlafzimmer"),
                              AreaEntryTest("schlaf_bett", "Schlafzimmer · Bett links"),
                              AreaEntryTest("schlaf_alt", "Altes Bett")])
    return MigrationVersion2(device_registry=devices,
                             area_registry=areas)


@pytest.mark.parametrize("case", ["active", "inactive"])
def test_migrate_gives_expected_file(case: str) -> None:
    result = _migration().migrate(_old_data(f"source_file_v1_{case}.json"))
    assert result == _fixture(f"source_file_v2_{case}.json")


def test_migrate_leaves_old_data_unchanged() -> None:
    old_data = _old_data("source_file_v1_active.json")
    before = copy.deepcopy(old_data)
    _migration().migrate(old_data)
    assert old_data == before


def test_migrate_empty_file_gives_empty_sections() -> None:
    result = _migration().migrate({})
    assert all(section == {} for section in result.values())


async def test_result_is_readable_by_source_file_and_save_load_adapter() -> None:
    source_file = SourceFile(store=StoreTest(_migration().migrate(_old_data("source_file_v1_active.json"))))
    await source_file.load()
    adapter = SaveLoadAdapterCategory(source_file=source_file)
    names = [category.get(CategoryMemberKey.NAME) for category in adapter.load_children(None)]
    assert names == ["Geräte", "Lampen", "Waise"]
