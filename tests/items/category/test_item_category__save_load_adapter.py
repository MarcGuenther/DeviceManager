"""Tests für SaveLoadAdapterCategory gegen ein echtes SourceFile (Class Scheme.md, 2.4, 3.9).

``source_file`` ist die Fixture aus ``tests/conftest.py``.
"""

import pytest

from custom_components.device_manager.framework.converter import JsonValueType
from custom_components.device_manager.framework.error import ErrorNotFound, ErrorRule, ErrorSource
from custom_components.device_manager.framework.item import EnumMemberSource
from custom_components.device_manager.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.items.category import CategoryMemberKey, SaveLoadAdapterCategory
from custom_components.device_manager.items.category.item_category__save_load_adapter import DEFAULT_ICON

CATEGORIES = EnumSourceFileSection.CATEGORIES


def _adapter(source_file: SourceFile,
             entries: dict[str, dict[str, JsonValueType]]) -> SaveLoadAdapterCategory:
    for id, entry in entries.items():
        source_file.set_values(CATEGORIES,
                               id,
                               entry)
    return SaveLoadAdapterCategory(source_file=source_file)


def _entry(name: str,
           position: int,
           parent_id: str | None = None) -> dict[str, JsonValueType]:
    entry: dict[str, JsonValueType] = {"name": name,
                                       "icon": "mdi:x",
                                       "position": position}
    if parent_id is not None:
        entry["parent_id"] = parent_id
    return entry


def test_load_uses_defaults_for_missing_keys(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"c": _entry("Licht", 0)})
    category = adapter.load("c")
    assert category.get(CategoryMemberKey.NAME) == "Licht"
    assert category.is_top_level
    assert category.get(CategoryMemberKey.COLOR) is None
    assert category.get(CategoryMemberKey.OFFER_AREAS) is None
    assert adapter.exists("c")
    assert not adapter.exists("x")


def test_load_missing_raises_not_found(source_file: SourceFile) -> None:
    with pytest.raises(ErrorNotFound):
        _adapter(source_file, {}).load("x")


@pytest.mark.parametrize("entry", [{"icon": "mdi:x", "position": 0},
                                   {"name": "A", "icon": "mdi:x", "position": True},
                                   {"name": "A", "icon": "mdi:x", "position": 0, "ha_label": "ja"}])
def test_invalid_entry_is_data_invalid(source_file: SourceFile,
                                       entry: dict[str, JsonValueType]) -> None:
    adapter = _adapter(source_file, {"c": entry})
    with pytest.raises(ErrorSource) as caught:
        adapter.load("c")
    assert caught.value.code == "data_invalid"


def test_save_writes_only_changed_keys_and_accepts(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"c": _entry("Licht", 0)})
    category = adapter.load("c")
    category.rename("Lampen")
    category.set(CategoryMemberKey.OFFER_LABELS, True)
    adapter.save(category)
    assert source_file.entry(CATEGORIES, "c") == {"name": "Lampen",
                                                  "icon": "mdi:x",
                                                  "position": 0,
                                                  "offer_labels": True}
    assert not category.changes(EnumMemberSource.DM)


def test_create_writes_entry_without_defaults(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {})
    category = adapter.create(name="  Licht ",
                              icon=None,
                              parent_id=None,
                              position=2)
    assert len(category.id) == 32
    assert source_file.entry(CATEGORIES, category.id) == {"name": "Licht",
                                                          "icon": DEFAULT_ICON,
                                                          "position": 2}
    assert not category.changes(EnumMemberSource.DM)
    assert adapter.load(category.id).get(CategoryMemberKey.NAME) == "Licht"


def test_create_with_parent_writes_parent_id(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"p": _entry("Haus", 0)})
    category = adapter.create(name="Küche",
                              icon="mdi:pot",
                              parent_id="p",
                              position=0)
    assert source_file.entry(CATEGORIES, category.id) == {"name": "Küche",
                                                          "icon": "mdi:pot",
                                                          "position": 0,
                                                          "parent_id": "p"}


def test_create_with_invalid_name_writes_nothing(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {})
    with pytest.raises(ErrorRule):
        adapter.create(name=" ",
                       icon=None,
                       parent_id=None,
                       position=0)
    assert source_file.section(CATEGORIES) == {}


def test_remove_deletes_entry(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"c": _entry("Licht", 0)})
    adapter.remove(adapter.load("c"))
    assert source_file.entry(CATEGORIES, "c") is None


def test_load_children_sorted_by_position(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"a": _entry("A", 1),
                                     "b": _entry("B", 0),
                                     "k": _entry("K", 0, parent_id="a")})
    assert [category.id for category in adapter.load_children(None)] == ["b", "a"]
    assert [category.id for category in adapter.load_children("a")] == ["k"]


def test_load_ancestors_parent_first(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"top": _entry("Top", 0),
                                     "mid": _entry("Mid", 0, parent_id="top"),
                                     "leaf": _entry("Leaf", 0, parent_id="mid")})
    assert [category.id for category in adapter.load_ancestors("leaf")] == ["mid", "top"]
    assert adapter.load_ancestors("top") == ()


def test_load_ancestors_stops_at_unknown_parent_and_cycle(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, {"orphan": _entry("O", 0, parent_id="gone"),
                                     "a": _entry("A", 0, parent_id="b"),
                                     "b": _entry("B", 0, parent_id="a")})
    assert adapter.load_ancestors("orphan") == ()
    assert [category.id for category in adapter.load_ancestors("a")] == ["b"]
