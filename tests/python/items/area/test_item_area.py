"""Tests für ItemArea und SaveLoadAdapterArea.

HA ersetzt eine Test-AreaRegistry, die das Protocol ``AreaRegistry``
strukturell erfüllt; wie HA wirft sie ``ValueError`` bei vergebenem Namen.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

import pytest

from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule, ErrorSource
from custom_components.device_manager.python.framework.item import EnumMemberSource
from custom_components.device_manager.python.items.area import AreaMemberKey, ItemArea, SaveLoadAdapterArea


@dataclass(frozen=True)
class AreaEntryTest:
    """Bereich wie ``homeassistant.helpers.area_registry.AreaEntry``."""

    id: str
    name: str
    icon: str | None = None
    floor_id: str | None = None


class AreaRegistryTest:
    """Bereiche im Speicher; merkt sich die Aufrufe von ``async_update``."""

    def __init__(self, areas: list[AreaEntryTest]) -> None:
        self.areas = {area.id: area for area in areas}
        self.updates: list[str] = []

    def async_get_area(self, area_id: str) -> AreaEntryTest | None:
        return self.areas.get(area_id)

    def async_list_areas(self) -> Iterable[AreaEntryTest]:
        return list(self.areas.values())

    def async_create(self,
                     name: str,
                     *,
                     floor_id: str | None = None,
                     icon: str | None = None) -> AreaEntryTest:
        self._check_name_free(name, None)
        entry = AreaEntryTest(name.lower().replace(" ", "_"), name, icon, floor_id)
        self.areas[entry.id] = entry
        return entry

    def async_update(self,
                     area_id: str,
                     *,
                     floor_id: str | None = None,
                     icon: str | None = None,
                     name: str = "") -> AreaEntryTest:
        self._check_name_free(name, area_id)
        self.updates.append(area_id)
        entry = replace(self.areas[area_id], name=name, icon=icon, floor_id=floor_id)
        self.areas[area_id] = entry
        return entry

    def async_delete(self, area_id: str) -> None:
        del self.areas[area_id]

    def _check_name_free(self,
                         name: str,
                         area_id: str | None) -> None:
        if any(area.name == name and area.id != area_id for area in self.areas.values()):
            raise ValueError(f"name {name} already in use")


KUECHE = AreaEntryTest("kueche", "Küche", "mdi:stove", "eg")
BAD = AreaEntryTest("bad", "Bad")


def _registry() -> AreaRegistryTest:
    return AreaRegistryTest([KUECHE, BAD])


def test_load_reads_registry_entry() -> None:
    area = SaveLoadAdapterArea(area_registry=_registry()).load("kueche")
    assert area.get(AreaMemberKey.NAME) == "Küche"
    assert area.get(AreaMemberKey.ICON) == "mdi:stove"
    assert area.get(AreaMemberKey.FLOOR_ID) == "eg"


def test_unknown_area_is_not_found() -> None:
    adapter = SaveLoadAdapterArea(area_registry=_registry())
    assert adapter.exists("bad")
    assert not adapter.exists("keller")
    with pytest.raises(ErrorNotFound):
        adapter.load("keller")


def test_load_all() -> None:
    adapter = SaveLoadAdapterArea(area_registry=_registry())
    assert [area.id for area in adapter.load_all()] == ["kueche", "bad"]


def test_rename_checks_rules() -> None:
    area = ItemArea(id="bad", name="Bad", icon=None, floor_id=None)
    with pytest.raises(ErrorRule) as info:
        area.rename("  ")
    assert info.value.code == "name_empty"


def test_save_writes_changes_to_registry() -> None:
    registry = _registry()
    adapter = SaveLoadAdapterArea(area_registry=registry)
    area = adapter.load("bad")
    area.rename("  Badezimmer  ")
    area.set(AreaMemberKey.FLOOR_ID, "og")
    adapter.save(area)
    assert registry.areas["bad"] == AreaEntryTest("bad", "Badezimmer", None, "og")
    assert not area.changes(EnumMemberSource.HA)


def test_save_without_changes_does_not_call_registry() -> None:
    registry = _registry()
    adapter = SaveLoadAdapterArea(area_registry=registry)
    adapter.save(adapter.load("bad"))
    assert registry.updates == []


def test_save_rejected_by_ha_keeps_changes() -> None:
    adapter = SaveLoadAdapterArea(area_registry=_registry())
    area = adapter.load("bad")
    area.rename("Küche")
    with pytest.raises(ErrorSource) as info:
        adapter.save(area)
    assert info.value.code == "ha_rejected"
    assert "„Küche“" in info.value.message
    assert area.changes(EnumMemberSource.HA)


def test_create_checks_name_and_returns_item_with_ha_id() -> None:
    registry = _registry()
    area = SaveLoadAdapterArea(area_registry=registry).create(name=" Flur ", icon="mdi:door", floor_id="eg")
    assert area.id == "flur"
    assert area.get(AreaMemberKey.NAME) == "Flur"
    assert area.get(AreaMemberKey.FLOOR_ID) == "eg"
    assert "flur" in registry.areas


def test_create_with_empty_name_does_not_call_registry() -> None:
    registry = _registry()
    with pytest.raises(ErrorRule):
        SaveLoadAdapterArea(area_registry=registry).create(name="", icon=None, floor_id=None)
    assert len(registry.areas) == 2


def test_create_with_used_name_is_ha_rejected() -> None:
    with pytest.raises(ErrorSource) as info:
        SaveLoadAdapterArea(area_registry=_registry()).create(name="Bad", icon=None, floor_id=None)
    assert info.value.code == "ha_rejected"
    assert "„Bad“" in info.value.message


def test_remove_deletes_in_registry() -> None:
    registry = _registry()
    adapter = SaveLoadAdapterArea(area_registry=registry)
    adapter.remove(adapter.load("bad"))
    assert "bad" not in registry.areas
