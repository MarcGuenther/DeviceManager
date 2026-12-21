"""Tests für SourceFile (Class Scheme.md, 3.9)."""

from collections.abc import Callable

import pytest

from custom_components.device_manager.python.framework.converter import JsonValueType
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile

DEVICES = EnumSourceFileSection.DEVICES


class StoreTest:
    """Test-Store: erfüllt das Protocol ``Store`` strukturell, ohne zu erben."""

    def __init__(self, data: dict[str, JsonValueType] | None = None) -> None:
        self.data = data
        self.delay_calls: list[float] = []
        self.data_func: Callable[[], dict[str, JsonValueType]] | None = None
        self.saved: dict[str, JsonValueType] | None = None

    async def async_load(self) -> dict[str, JsonValueType] | None:
        return self.data

    def async_delay_save(self,
                         data_func: Callable[[], dict[str, JsonValueType]],
                         delay: float) -> None:
        self.delay_calls.append(delay)
        self.data_func = data_func

    async def async_save(self, data: dict[str, JsonValueType]) -> None:
        self.saved = data


async def test_missing_file_gives_empty_sections() -> None:
    source_file = SourceFile(store=StoreTest())
    await source_file.load()
    assert source_file.section(DEVICES) == {}
    assert source_file.entry(DEVICES, "a") is None


async def test_load_reads_sections_and_keeps_unknown_sections_empty() -> None:
    source_file = SourceFile(store=StoreTest({"devices": {"a": {"person_id": "marc"}}}))
    await source_file.load()
    assert source_file.entry(DEVICES, "a") == {"person_id": "marc"}
    assert source_file.section(EnumSourceFileSection.PERSONS) == {}


async def test_load_rejects_entry_that_is_no_object() -> None:
    source_file = SourceFile(store=StoreTest({"devices": {"a": 5}}))
    with pytest.raises(TypeError):
        await source_file.load()


def test_set_values_replaces_only_given_keys_and_schedules_save() -> None:
    store = StoreTest()
    source_file = SourceFile(store=store)
    source_file.set_values(DEVICES, "a", {"person_id": "marc", "description": "Flur"})
    source_file.set_values(DEVICES, "a", {"person_id": "anna"})
    assert source_file.entry(DEVICES, "a") == {"person_id": "anna", "description": "Flur"}
    assert store.delay_calls == [10.0, 10.0]
    assert store.data_func is not None
    assert store.data_func()["devices"] == {"a": {"person_id": "anna", "description": "Flur"}}


def test_readers_get_copies() -> None:
    source_file = SourceFile(store=StoreTest())
    source_file.set_values(DEVICES, "a", {"info": {"name": "x"}})
    entry = source_file.entry(DEVICES, "a")
    assert entry is not None
    entry["info"] = None
    source_file.section(DEVICES)["a"]["info"] = None
    assert source_file.entry(DEVICES, "a") == {"info": {"name": "x"}}


def test_remove_values_removes_only_given_keys_and_saves_only_if_present() -> None:
    store = StoreTest()
    source_file = SourceFile(store=store)
    source_file.remove_values(DEVICES, "a", ["model"])
    assert not store.delay_calls
    source_file.set_values(DEVICES, "a", {"person_id": "marc", "model": None})
    source_file.remove_values(DEVICES, "a", ["model", "manufacturer"])
    assert source_file.entry(DEVICES, "a") == {"person_id": "marc"}
    assert len(store.delay_calls) == 2
    source_file.remove_values(DEVICES, "a", ["model"])
    assert len(store.delay_calls) == 2


def test_remove_entry_schedules_save_only_if_present() -> None:
    store = StoreTest()
    source_file = SourceFile(store=store)
    source_file.remove_entry(DEVICES, "a")
    assert not store.delay_calls
    source_file.set_values(DEVICES, "a", {"person_id": "marc"})
    source_file.remove_entry(DEVICES, "a")
    assert source_file.entry(DEVICES, "a") is None
    assert len(store.delay_calls) == 2


async def test_flush_writes_whole_file_at_once() -> None:
    store = StoreTest()
    source_file = SourceFile(store=store)
    source_file.set_values(EnumSourceFileSection.SETTINGS, "main", {"person_labels": True})
    await source_file.flush()
    assert store.saved is not None
    assert store.saved["settings"] == {"main": {"person_labels": True}}
    assert store.saved["devices"] == {}
