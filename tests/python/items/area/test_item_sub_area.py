"""Tests für ItemSubArea und SaveLoadAdapterSubArea (Class Scheme.md, 2.5).

``source_file`` ist die Fixture aus ``tests/conftest.py``.
"""

import pytest

from custom_components.device_manager.python.framework.converter import JsonValueType
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule, ErrorSource
from custom_components.device_manager.python.framework.item import EnumMemberSource
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.area import ItemSubArea, SaveLoadAdapterSubArea, SubAreaMemberKey
from custom_components.device_manager.python.items.settings import EnumSubareaMode

SUB_AREAS = EnumSourceFileSection.SUB_AREAS


def _sub_area(*,
              ha_area_id: str | None = None,
              ha_name: str | None = None) -> ItemSubArea:
    return ItemSubArea(id="s",
                       parent_id="schlafzimmer",
                       ha_area_id=ha_area_id,
                       name="Bett links",
                       icon=None,
                       color=None,
                       ha_name=ha_name)


def _adapter(source_file: SourceFile,
             entries: dict[str, dict[str, JsonValueType]]) -> SaveLoadAdapterSubArea:
    for id, entry in entries.items():
        source_file.set_values(SUB_AREAS,
                               id,
                               entry)
    return SaveLoadAdapterSubArea(source_file=source_file)


def test_is_area() -> None:
    assert not _sub_area().is_area
    assert _sub_area(ha_area_id="bett_links").is_area


@pytest.mark.parametrize(("mode", "result"), [(EnumSubareaMode.PREFIXED, "Schlafzimmer · Bett links"),
                                              (EnumSubareaMode.OWN_NAME, "Bett links")])
def test_ha_base_name(mode: EnumSubareaMode,
                      result: str) -> None:
    assert _sub_area().ha_base_name(parent_name="Schlafzimmer",
                                    mode=mode) == result


def test_ha_base_name_in_label_mode_is_rule_error() -> None:
    with pytest.raises(ErrorRule) as info:
        _sub_area().ha_base_name(parent_name="Schlafzimmer",
                                 mode=EnumSubareaMode.LABEL)
    assert info.value.code == "mode_without_area"


def test_is_renamed_in_ha() -> None:
    assert not _sub_area().is_renamed_in_ha("Egal")
    sub_area = _sub_area(ha_area_id="a", ha_name="Schlafzimmer · Bett links")
    assert not sub_area.is_renamed_in_ha("Schlafzimmer · Bett links")
    assert sub_area.is_renamed_in_ha("Schlafzimmer · Bett")


def test_rename_checks_rules() -> None:
    sub_area = _sub_area()
    sub_area.rename("  Bett rechts ")
    assert sub_area.get(SubAreaMemberKey.NAME) == "Bett rechts"
    with pytest.raises(ErrorRule):
        sub_area.rename("")


def test_load_uses_none_for_missing_keys(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"s": {"parent_id": "p", "name": "Bett"}})
    sub_area = adapter.load("s")
    assert sub_area.get(SubAreaMemberKey.PARENT_ID) == "p"
    assert sub_area.get(SubAreaMemberKey.HA_AREA_ID) is None
    assert sub_area.get(SubAreaMemberKey.HA_NAME) is None
    assert adapter.exists("s")
    assert not adapter.exists("x")
    with pytest.raises(ErrorNotFound):
        adapter.load("x")


@pytest.mark.parametrize("entry", [{"name": "Bett"},
                                   {"parent_id": "p"},
                                   {"parent_id": "p", "name": "Bett", "color": 3}])
def test_invalid_entry_is_data_invalid(source_file: SourceFile,
                                       entry: dict[str, JsonValueType]) -> None:
    adapter = _adapter(source_file, {"s": entry})
    with pytest.raises(ErrorSource) as caught:
        adapter.load("s")
    assert caught.value.code == "data_invalid"


def test_load_children_sorted_by_name(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"a": {"parent_id": "p", "name": "schrank"},
                                     "b": {"parent_id": "q", "name": "Anderes"},
                                     "c": {"parent_id": "p", "name": "Bett"}})
    assert [sub_area.id for sub_area in adapter.load_children("p")] == ["c", "a"]


def test_find_by_ha_area(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"a": {"parent_id": "p", "name": "Bett"},
                                     "b": {"parent_id": "p", "name": "Schrank", "ha_area_id": "schrank"}})
    found = adapter.find_by_ha_area("schrank")
    assert found is not None
    assert found.id == "b"
    assert adapter.find_by_ha_area("bett") is None


def test_save_writes_only_changed_keys_and_accepts(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"s": {"parent_id": "p", "name": "Bett"}})
    sub_area = adapter.load("s")
    sub_area.set(SubAreaMemberKey.HA_AREA_ID, "bett")
    sub_area.set(SubAreaMemberKey.HA_NAME, "Schlafzimmer · Bett")
    adapter.save(sub_area)
    assert source_file.entry(SUB_AREAS, "s") == {"parent_id": "p",
                                                 "name": "Bett",
                                                 "ha_area_id": "bett",
                                                 "ha_name": "Schlafzimmer · Bett"}
    assert not sub_area.changes(EnumMemberSource.DM)


def test_create_writes_entry_without_none_values(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {})
    sub_area = adapter.create(parent_id="p",
                              name=" Bett ",
                              icon="mdi:bed",
                              color=None)
    assert len(sub_area.id) == 32
    assert not sub_area.is_area
    assert source_file.entry(SUB_AREAS, sub_area.id) == {"parent_id": "p",
                                                         "name": "Bett",
                                                         "icon": "mdi:bed"}
    assert not sub_area.changes(EnumMemberSource.DM)


def test_create_with_empty_name_writes_nothing(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {})
    with pytest.raises(ErrorRule):
        adapter.create(parent_id="p", name=" ", icon=None, color=None)
    assert adapter.load_all() == []


def test_remove_deletes_entry(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"s": {"parent_id": "p", "name": "Bett"}})
    adapter.remove(adapter.load("s"))
    assert not adapter.exists("s")
