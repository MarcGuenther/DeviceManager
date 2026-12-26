"""Tests für ServiceCategory und ApiCategory.

Test-Fakes für Geräte aus ``test_item_device__save_load_adapter``, Test-Verbindung aus ``test_item_floor__service``.
"""

import asyncio

import pytest

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.category import CategoryMemberKey, SaveLoadAdapterCategory
from custom_components.device_manager.python.items.category.item_category__api import ApiCategory
from custom_components.device_manager.python.items.category.item_category__service import ServiceCategory
from custom_components.device_manager.python.items.device import DeviceMemberKey, SaveLoadAdapterDevice
from tests.python.items.device.test_item_device__save_load_adapter import HUE, ConfigEntriesTest, DeviceRegistryTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest

KEY = CategoryMemberKey


class Setup:
    """Kategorien ``a`` (mit Kind ``a1``) und ``b``; Gerät ``hue1`` in ``a``."""

    def __init__(self, source_file: SourceFile) -> None:
        self.categories = SaveLoadAdapterCategory(source_file=source_file)
        self.devices = SaveLoadAdapterDevice(device_registry=DeviceRegistryTest([HUE]),
                                             config_entries=ConfigEntriesTest(),
                                             config_entry_id="dm_entry",
                                             source_file=source_file,
                                             conflict_guard=ConflictGuard(limit=5, window_seconds=30))
        self.service = ServiceCategory(lock=asyncio.Lock(),
                                       syncs=(),
                                       notify_updated=lambda: None,
                                       save_load_adapter_category=self.categories,
                                       save_load_adapter_device=self.devices)
        self.a = self.categories.create(name="Licht", icon=None, parent_id=None, position=0).id
        self.b = self.categories.create(name="Heizung", icon=None, parent_id=None, position=1).id
        self.a1 = self.categories.create(name="Decke", icon=None, parent_id=self.a, position=0).id
        source_file.set_values(EnumSourceFileSection.DEVICES, "hue1", {"category_id": self.a})

    def names(self, parent_id: str | None) -> list[str]:
        return [category.get(KEY.NAME) for category in self.categories.load_children(parent_id)]


@pytest.fixture
def setup(source_file: SourceFile) -> Setup:
    return Setup(source_file)


async def test_create_appends_with_values(setup: Setup) -> None:
    category = await setup.service.create(name="Sensoren", icon=None, parent_id=None,
                                          values={"color": "#ff0000", "offer_areas": True})
    assert setup.names(None) == ["Licht", "Heizung", "Sensoren"]
    loaded = setup.categories.load(category.id)
    assert loaded.get(KEY.COLOR) == "#ff0000"
    assert loaded.get(KEY.OFFER_AREAS) is True


async def test_create_rejects_duplicate_and_reserved_name(setup: Setup) -> None:
    for name in ("licht", "Nicht zugeordnet"):
        with pytest.raises(ErrorRule) as info:
            await setup.service.create(name=name, icon=None, parent_id=None, values={})
        assert info.value.code == "duplicate_name"
    await setup.service.create(name="Licht", icon=None, parent_id=setup.a, values={})
    assert setup.names(setup.a) == ["Decke", "Licht"]


async def test_create_with_unknown_key_creates_nothing(setup: Setup) -> None:
    with pytest.raises(ErrorRule) as info:
        await setup.service.create(name="Neu", icon=None, parent_id=None, values={"level": 1})
    assert info.value.code == "key_invalid"
    assert setup.names(None) == ["Licht", "Heizung"]


async def test_update_sets_values_and_moves_with_parent_id(setup: Setup) -> None:
    await setup.service.update(setup.b, {"name": "Wärme", "icon": "", "ha_label": False, "parent_id": setup.a})
    assert setup.names(None) == ["Licht"]
    assert setup.names(setup.a) == ["Decke", "Wärme"]
    moved = setup.categories.load(setup.b)
    assert moved.get(KEY.ICON) == "mdi:devices"
    assert moved.get(KEY.HA_LABEL) is False
    assert moved.get(KEY.POSITION) == 1


async def test_update_rejected_for_name_on_new_level_changes_nothing(setup: Setup) -> None:
    with pytest.raises(ErrorRule) as info:
        await setup.service.update(setup.b, {"parent_id": setup.a, "icon": "mdi:fire", "name": "Decke"})
    assert info.value.code == "duplicate_name"
    assert setup.names(None) == ["Licht", "Heizung"]
    assert setup.names(setup.a) == ["Decke"]
    assert setup.categories.load(setup.b).get(KEY.ICON) == "mdi:devices"


async def test_update_checks_only_new_name_on_new_level(setup: Setup) -> None:
    category = await setup.service.create(name="Decke", icon=None, parent_id=None, values={})
    await setup.service.update(category.id, {"parent_id": setup.a, "name": "Wand"})
    assert setup.names(None) == ["Licht", "Heizung"]
    assert setup.names(setup.a) == ["Decke", "Wand"]


async def test_move_reorders_and_prevents_cycles(setup: Setup) -> None:
    await setup.service.move(setup.b, None, 0)
    assert setup.names(None) == ["Heizung", "Licht"]
    with pytest.raises(ErrorRule) as info:
        await setup.service.move(setup.a, setup.a1, None)
    assert info.value.code == "move_into_self"
    with pytest.raises(ErrorNotFound):
        await setup.service.move(setup.a, "gone", None)


async def test_delete_lifts_children_with_counter_and_unassigns_devices(setup: Setup) -> None:
    await setup.service.create(name="Decke", icon=None, parent_id=None, values={})
    await setup.service.delete(setup.a)
    assert setup.names(None) == ["Decke 2", "Heizung", "Decke"]
    assert setup.devices.load("hue1").get(DeviceMemberKey.CATEGORY_ID) is None


async def test_create_defaults_are_normal_categories(source_file: SourceFile) -> None:
    categories = SaveLoadAdapterCategory(source_file=source_file)
    service = Setup(source_file).service
    for category in categories.load_all():
        categories.remove(category)
    await service.create_defaults()
    assert [category.get(KEY.NAME) for category in categories.load_children(None)] == ["Geräte",
                                                                                       "Hilfsgeräte",
                                                                                       "Integrationen"]


async def test_api_translates_today_format(setup: Setup) -> None:
    connection = ConnectionTest()
    api = ApiCategory(service_category=setup.service)
    await api.update(connection, {"id": 1, "category_id": setup.b, "offer": {"persons": True}, "color": None})
    await api.create(connection, {"id": 2, "name": "Licht"})
    assert connection.results == [(1, None)]
    assert [(msg_id, code) for msg_id, code, _ in connection.errors] == [(2, "duplicate_name")]
    assert setup.categories.load(setup.b).get(KEY.OFFER_PERSONS) is True


def test_api_commands() -> None:
    names = sorted(name for name, _, _ in api_commands(ApiCategory))
    assert names == ["category/create", "category/delete", "category/move", "category/update"]
