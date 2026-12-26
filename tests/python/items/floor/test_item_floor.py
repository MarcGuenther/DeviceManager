"""Tests für ItemFloor und SaveLoadAdapterFloor.

HA ersetzt eine Test-FloorRegistry, die das Protocol ``FloorRegistry``
strukturell erfüllt; wie HA wirft sie ``ValueError`` bei vergebenem Namen.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

import pytest

from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule, ErrorSource
from custom_components.device_manager.python.framework.item import EnumMemberSource
from custom_components.device_manager.python.items.floor import FloorMemberKey, ItemFloor, SaveLoadAdapterFloor


@dataclass(frozen=True)
class FloorEntryTest:
    """Etage wie ``homeassistant.helpers.floor_registry.FloorEntry``."""

    floor_id: str
    name: str
    icon: str | None = None
    level: int | None = None


class FloorRegistryTest:
    """Etagen im Speicher; merkt sich die Aufrufe von ``async_update``."""

    def __init__(self, floors: list[FloorEntryTest]) -> None:
        self.floors = {floor.floor_id: floor for floor in floors}
        self.updates: list[str] = []

    def async_get_floor(self, floor_id: str) -> FloorEntryTest | None:
        return self.floors.get(floor_id)

    def async_list_floors(self) -> Iterable[FloorEntryTest]:
        return list(self.floors.values())

    def async_create(self,
                     name: str,
                     *,
                     icon: str | None = None,
                     level: int | None = None) -> FloorEntryTest:
        self._check_name_free(name, None)
        entry = FloorEntryTest(name.lower().replace(" ", "_"), name, icon, level)
        self.floors[entry.floor_id] = entry
        return entry

    def async_update(self,
                     floor_id: str,
                     *,
                     icon: str | None = None,
                     level: int | None = None,
                     name: str = "") -> FloorEntryTest:
        self._check_name_free(name, floor_id)
        self.updates.append(floor_id)
        entry = replace(self.floors[floor_id], name=name, icon=icon, level=level)
        self.floors[floor_id] = entry
        return entry

    def async_delete(self, floor_id: str) -> None:
        del self.floors[floor_id]

    def _check_name_free(self,
                         name: str,
                         floor_id: str | None) -> None:
        if any(floor.name == name and floor.floor_id != floor_id for floor in self.floors.values()):
            raise ValueError(f"name {name} already in use")


EG = FloorEntryTest("eg", "Erdgeschoss", "mdi:home-floor-0", 0)
OG = FloorEntryTest("og", "Obergeschoss")


def _registry() -> FloorRegistryTest:
    return FloorRegistryTest([EG, OG])


def test_load_reads_registry_entry() -> None:
    floor = SaveLoadAdapterFloor(floor_registry=_registry()).load("eg")
    assert floor.get(FloorMemberKey.NAME) == "Erdgeschoss"
    assert floor.get(FloorMemberKey.ICON) == "mdi:home-floor-0"
    assert floor.get(FloorMemberKey.LEVEL) == 0


def test_unknown_floor_is_not_found() -> None:
    adapter = SaveLoadAdapterFloor(floor_registry=_registry())
    assert adapter.exists("eg")
    assert not adapter.exists("keller")
    with pytest.raises(ErrorNotFound):
        adapter.load("keller")


def test_load_all() -> None:
    adapter = SaveLoadAdapterFloor(floor_registry=_registry())
    assert [floor.id for floor in adapter.load_all()] == ["eg", "og"]


@pytest.mark.parametrize(("name", "code"), [("  ", "name_empty"),
                                            ("x" * 51, "name_too_long")])
def test_rename_checks_rules(name: str,
                             code: str) -> None:
    floor = ItemFloor(id="eg", name="Erdgeschoss", icon=None, level=None)
    with pytest.raises(ErrorRule) as info:
        floor.rename(name)
    assert info.value.code == code


def test_save_writes_changes_to_registry() -> None:
    registry = _registry()
    adapter = SaveLoadAdapterFloor(floor_registry=registry)
    floor = adapter.load("og")
    floor.rename("  Dach  ")
    floor.set(FloorMemberKey.LEVEL, 2)
    adapter.save(floor)
    assert registry.floors["og"] == FloorEntryTest("og", "Dach", None, 2)
    assert not floor.changes(EnumMemberSource.HA)


def test_save_without_changes_does_not_call_registry() -> None:
    registry = _registry()
    adapter = SaveLoadAdapterFloor(floor_registry=registry)
    adapter.save(adapter.load("og"))
    assert registry.updates == []


def test_save_rejected_by_ha_keeps_changes() -> None:
    adapter = SaveLoadAdapterFloor(floor_registry=_registry())
    floor = adapter.load("og")
    floor.rename("Erdgeschoss")
    with pytest.raises(ErrorSource) as info:
        adapter.save(floor)
    assert info.value.code == "ha_rejected"
    assert "„Erdgeschoss“" in info.value.message
    assert floor.changes(EnumMemberSource.HA)


def test_create_checks_name_and_returns_item_with_ha_id() -> None:
    registry = _registry()
    floor = SaveLoadAdapterFloor(floor_registry=registry).create(name=" Keller ", icon=None, level=-1)
    assert floor.id == "keller"
    assert floor.get(FloorMemberKey.NAME) == "Keller"
    assert floor.get(FloorMemberKey.LEVEL) == -1
    assert "keller" in registry.floors


def test_create_with_empty_name_does_not_call_registry() -> None:
    registry = _registry()
    with pytest.raises(ErrorRule):
        SaveLoadAdapterFloor(floor_registry=registry).create(name="", icon=None, level=None)
    assert len(registry.floors) == 2


def test_create_with_used_name_is_ha_rejected() -> None:
    with pytest.raises(ErrorSource) as info:
        SaveLoadAdapterFloor(floor_registry=_registry()).create(name="Erdgeschoss", icon=None, level=None)
    assert info.value.code == "ha_rejected"
    assert "„Erdgeschoss“" in info.value.message


def test_remove_deletes_in_registry() -> None:
    registry = _registry()
    adapter = SaveLoadAdapterFloor(floor_registry=registry)
    adapter.remove(adapter.load("og"))
    assert "og" not in registry.floors
