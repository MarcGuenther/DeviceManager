"""Tests für Item, MemberKey und MemberKeySettable (Class Scheme.md, 3.4)."""

from typing import Final

import pytest

from custom_components.device_manager.python.framework.converter import CONVERTER_JSON_STR_NULLABLE
from custom_components.device_manager.python.framework.item import (EnumMemberSource,
                                                                    Item,
                                                                    MemberKey,
                                                                    MemberKeySettable)


class SampleMemberKey:
    """Schlüssel des Test-Items, geordnet nach Quelle."""

    AREA_ID: Final = MemberKeySettable[str | None](source=EnumMemberSource.HA,
                                                   name="area_id")
    NAME: Final = MemberKey[str](source=EnumMemberSource.HA,
                                 name="name")
    NOTE: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM,
                                                name="note")


class ItemSample(Item):
    """Kleinstes Item für die Tests."""

    def __init__(self, *,
                 id: str,
                 area_id: str | None,
                 name: str,
                 note: str | None) -> None:
        super().__init__(id=id)
        self._add_member(SampleMemberKey.AREA_ID,
                         area_id)
        self._add_member(SampleMemberKey.NAME,
                         name)
        self._add_member(SampleMemberKey.NOTE,
                         note,
                         CONVERTER_JSON_STR_NULLABLE)

    def rename(self, name: str) -> None:
        """Ändern mit Regel: nur über eine fachliche Methode."""
        self._member(SampleMemberKey.NAME).set(name.strip())


class ItemOther(Item):
    """Zweite Ableitung ohne Member, für den Vergleich."""


def _sample(item_id: str = "d1") -> ItemSample:
    return ItemSample(id=item_id,
                      area_id="kitchen",
                      name="Lamp",
                      note=None)


def test_get_returns_start_value() -> None:
    item = _sample()
    assert item.get(SampleMemberKey.AREA_ID) == "kitchen"
    assert item.get(SampleMemberKey.NAME) == "Lamp"


def test_constructor_is_not_a_change() -> None:
    item = _sample()
    assert item.changes(EnumMemberSource.HA) == {}
    assert item.changes(EnumMemberSource.DM) == {}


def test_set_changes_value() -> None:
    item = _sample()
    item.set(SampleMemberKey.AREA_ID, "hall")
    assert item.get(SampleMemberKey.AREA_ID) == "hall"


def test_set_none_clears_value() -> None:
    item = _sample()
    item.set(SampleMemberKey.AREA_ID, None)
    assert item.get(SampleMemberKey.AREA_ID) is None


def test_method_with_rule_changes_member() -> None:
    item = _sample()
    item.rename("  Ceiling  ")
    assert item.get(SampleMemberKey.NAME) == "Ceiling"


def test_changes_are_filtered_by_source() -> None:
    item = _sample()
    item.set(SampleMemberKey.AREA_ID, "hall")
    item.set(SampleMemberKey.NOTE, "new")
    assert item.changes(EnumMemberSource.HA) == {SampleMemberKey.AREA_ID: "hall"}
    assert item.changes(EnumMemberSource.DM) == {SampleMemberKey.NOTE: "new"}
    assert item.changes(EnumMemberSource.INFO) == {}


def test_changes_json_uses_name_and_converter() -> None:
    item = _sample()
    item.set(SampleMemberKey.NOTE, "new")
    assert item.changes_json(EnumMemberSource.DM) == {"note": "new"}
    assert item.changes_json(EnumMemberSource.HA) == {}


def test_changes_json_without_converter_is_programming_error() -> None:
    item = _sample()
    item.set(SampleMemberKey.AREA_ID, "hall")
    with pytest.raises(RuntimeError):
        item.changes_json(EnumMemberSource.HA)


def test_set_back_to_start_is_no_change() -> None:
    item = _sample()
    item.set(SampleMemberKey.AREA_ID, "hall")
    item.set(SampleMemberKey.AREA_ID, "kitchen")
    assert item.changes(EnumMemberSource.HA) == {}


def test_accept_changes_clears_all_changes() -> None:
    item = _sample()
    item.set(SampleMemberKey.AREA_ID, "hall")
    item.set(SampleMemberKey.NOTE, "new")
    item.accept_changes()
    assert item.changes(EnumMemberSource.HA) == {}
    assert item.changes(EnumMemberSource.DM) == {}
    assert item.get(SampleMemberKey.AREA_ID) == "hall"


def test_add_member_twice_is_programming_error() -> None:
    item = _sample()
    with pytest.raises(RuntimeError):
        item._add_member(SampleMemberKey.NAME, "again")  # pylint: disable=protected-access


def test_items_with_same_class_and_id_are_equal() -> None:
    assert _sample("d1") == _sample("d1")
    assert hash(_sample("d1")) == hash(_sample("d1"))
    assert _sample("d1") != _sample("d2")


def test_items_of_different_classes_are_not_equal() -> None:
    assert _sample("x") != ItemOther(id="x")


def test_member_keys_with_same_values_are_equal() -> None:
    key = MemberKey[str](source=EnumMemberSource.HA,
                         name="name")
    assert key == SampleMemberKey.NAME
    assert hash(key) == hash(SampleMemberKey.NAME)


def test_settable_key_differs_from_plain_key() -> None:
    plain = MemberKey[str | None](source=EnumMemberSource.HA,
                                  name="area_id")
    assert plain != SampleMemberKey.AREA_ID


def test_member_keys_with_same_source_and_name_are_equal_and_hash_alike() -> None:
    key = MemberKeySettable[str | None](source=EnumMemberSource.HA, name="area_id")
    assert key == SampleMemberKey.AREA_ID
    assert hash(key) == hash(SampleMemberKey.AREA_ID)
    assert {SampleMemberKey.AREA_ID: 1}[key] == 1
    assert MemberKey[str](source=EnumMemberSource.DM, name="name") != SampleMemberKey.NAME
