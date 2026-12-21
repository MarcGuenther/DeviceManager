"""Tests für die Schablonenmethoden des SaveLoadAdapters (Class Scheme.md, 3.1)."""

from typing import Final, override

import pytest

from custom_components.device_manager.python.framework.converter import CONVERTER_JSON_STR_NULLABLE, JsonValueType
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorSource
from custom_components.device_manager.python.framework.item import EnumMemberSource, Item, MemberKeySettable
from custom_components.device_manager.python.framework.save_load_adapter import SaveLoadAdapter


class SampleMemberKey:
    """Schlüssel des Test-Items."""

    NOTE: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM,
                                                name="note")


class ItemSample(Item):
    """Kleinstes Item mit einem DM-Member."""

    ITEM_NAME = "Beispiel"

    def __init__(self, *,
                 id: str,
                 note: str | None) -> None:
        super().__init__(id=id)
        self._add_member(SampleMemberKey.NOTE,
                         note,
                         CONVERTER_JSON_STR_NULLABLE)


class SaveLoadAdapterSample(SaveLoadAdapter[ItemSample]):
    """Test-Adapter über ein dict als Quelle (statt SourceFile)."""

    def __init__(self, *,
                 source: dict[str, JsonValueType],
                 fail_write: bool = False) -> None:
        self._source: Final[dict[str, JsonValueType]] = source
        self._fail_write: Final[bool] = fail_write

    @override
    def exists(self, id: str) -> bool:
        return id in self._source

    @override
    def _read(self, id: str) -> ItemSample:
        if id not in self._source:
            raise ErrorNotFound(code="not_found",
                                message=id)
        return ItemSample(id=id,
                          note=CONVERTER_JSON_STR_NULLABLE.from_json(self._source[id]))

    @override
    def _read_all(self) -> list[ItemSample]:
        return [self._read(id) for id in self._source]

    @override
    def _write(self, item: ItemSample) -> None:
        if self._fail_write:
            raise ErrorSource(code="save_failed",
                              message="Quelle lehnt ab")
        self._source[item.id] = CONVERTER_JSON_STR_NULLABLE.to_json(item.get(SampleMemberKey.NOTE))


def test_item_class_comes_from_type_parameter() -> None:
    assert SaveLoadAdapterSample._item_class is ItemSample
    assert SaveLoadAdapterSample(source={})._item_name == "Beispiel"


def test_load_many_and_load_all() -> None:
    adapter = SaveLoadAdapterSample(source={"a": "x", "b": None})
    assert [item.id for item in adapter.load_many(["b", "a"])] == ["b", "a"]
    assert [item.id for item in adapter.load_all()] == ["a", "b"]
    assert adapter.exists("a")
    assert not adapter.exists("c")


def test_load_missing_raises_not_found() -> None:
    with pytest.raises(ErrorNotFound):
        SaveLoadAdapterSample(source={}).load("c")


def test_invalid_data_becomes_error_source_with_cause() -> None:
    adapter = SaveLoadAdapterSample(source={"a": 5})
    for load in (lambda: adapter.load("a"), adapter.load_all):
        with pytest.raises(ErrorSource) as caught:
            load()
        assert caught.value.code == "data_invalid"
        assert isinstance(caught.value.__cause__, TypeError)


def test_save_writes_and_accepts_changes() -> None:
    source: dict[str, JsonValueType] = {"a": None}
    adapter = SaveLoadAdapterSample(source=source)
    item = adapter.load("a")
    item.set(SampleMemberKey.NOTE,
             "neu")
    adapter.save(item)
    assert source["a"] == "neu"
    assert not item.changes(EnumMemberSource.DM)


def test_failed_write_keeps_changes_open() -> None:
    adapter = SaveLoadAdapterSample(source={"a": None},
                                    fail_write=True)
    item = adapter.load("a")
    item.set(SampleMemberKey.NOTE,
             "neu")
    with pytest.raises(ErrorSource):
        adapter.save(item)
    assert item.changes(EnumMemberSource.DM)
