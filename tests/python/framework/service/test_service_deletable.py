"""Tests für ServiceDeletable mit SaveLoadAdapterDeletable (Class Scheme.md, 3.1, 3.3)."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any, override

from custom_components.device_manager.python.framework.converter import CONVERTER_JSON_DATETIME_NULLABLE, JsonValueType
from custom_components.device_manager.python.framework.item import EnumMemberSource, ItemDeletable
from custom_components.device_manager.python.framework.save_load_adapter import SaveLoadAdapterDeletable
from custom_components.device_manager.python.framework.service import ServiceDeletable
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
KEEP = timedelta(days=ItemDeletable.DELETED_KEEP_DAYS)
SECTION = EnumSourceFileSection.DEVICES


class ItemSampleDeletable(ItemDeletable):
    """Kleinste Ableitung von ``ItemDeletable``."""

    ITEM_NAME = "Beispiel"


class SaveLoadAdapterSampleDeletable(SaveLoadAdapterDeletable[ItemSampleDeletable, str]):
    """HA-Eintrag ist hier nur die ID; ``ha_ids`` spielt die Registry."""

    def __init__(self, source_file: SourceFile) -> None:
        super().__init__(source_file=source_file, section=SECTION)
        self.ha_ids: list[str] = []
        self.applied: list[str] = []

    @override
    def apply_overridden(self, item: ItemSampleDeletable) -> bool:
        self.applied.append(item.id)
        return False

    @override
    def _ha_entry(self, id: str) -> str | None:
        return id if id in self.ha_ids else None

    @override
    def _ha_entries(self) -> dict[str, str]:
        return {id: id for id in self.ha_ids}

    @override
    def _from_sources(self, id: str, entry: str | None, data: dict[str, JsonValueType] | None) -> ItemSampleDeletable:
        data = data or {}
        return ItemSampleDeletable(id=id,
                                   exists=entry is not None,
                                   deleted_at=CONVERTER_JSON_DATETIME_NULLABLE.from_json(data.get("deleted_at")))

    @override
    def _write(self, item: ItemSampleDeletable) -> None:
        self._source_file.set_values(SECTION, item.id, item.changes_json(EnumMemberSource.DM))


class ServiceSampleDeletable(ServiceDeletable[ItemSampleDeletable]):
    """Gibt die Kerne als Eingänge frei, wie Gerät und Entität."""

    def __init__(self, adapter: SaveLoadAdapterSampleDeletable, now: list[datetime], updates: list[str]) -> None:
        super().__init__(lock=asyncio.Lock(),
                         syncs=(),
                         notify_updated=lambda: updates.append("updated"),
                         now=lambda: now[0])
        self._adapter = adapter

    @property
    @override
    def _save_load_adapter_deletable(self) -> SaveLoadAdapterDeletable[ItemSampleDeletable, Any]:
        return self._adapter

    async def handle_removed(self) -> None:
        async def work() -> bool:
            return self._mark_deleted(self._adapter.load_all())
        await self._run_if_changed(work)

    async def handle_returned(self, id: str) -> None:
        async def work() -> None:
            self._restore(self._adapter.load(id))
        await self._run(work)


def _setup(source_file: SourceFile) -> tuple[SaveLoadAdapterSampleDeletable, ServiceSampleDeletable, list[datetime],
                                             list[str]]:
    adapter = SaveLoadAdapterSampleDeletable(source_file)
    adapter.ha_ids = ["a", "b"]
    source_file.set_values(SECTION, "a", {"note": "x"})
    now = [NOW]
    updates: list[str] = []
    return adapter, ServiceSampleDeletable(adapter, now, updates), now, updates


def _deleted_at(adapter: SaveLoadAdapterSampleDeletable, id: str) -> datetime | None:
    return adapter.load(id).get(ItemDeletable.DELETED_AT)


async def test_removed_marks_only_missing_items_with_data_once(source_file: SourceFile) -> None:
    adapter, service, now, updates = _setup(source_file)
    adapter.ha_ids = ["b"]
    await service.handle_removed()
    assert _deleted_at(adapter, "a") == NOW
    assert not adapter.exists("c")
    now[0] = NOW + timedelta(days=1)
    await service.handle_removed()
    assert _deleted_at(adapter, "a") == NOW
    assert updates == ["updated"]


async def test_returned_restores_and_applies_overridden(source_file: SourceFile) -> None:
    adapter, service, _, _ = _setup(source_file)
    adapter.ha_ids = ["b"]
    await service.handle_removed()
    adapter.ha_ids = ["a", "b"]
    await service.handle_returned("a")
    assert _deleted_at(adapter, "a") is None
    assert adapter.applied == ["a"]


async def test_discard_expired_removes_only_expired_missing(source_file: SourceFile) -> None:
    adapter, service, now, _ = _setup(source_file)
    adapter.ha_ids = ["b"]
    await service.handle_removed()
    now[0] = NOW + KEEP - timedelta(seconds=1)
    await service.discard_expired()
    assert adapter.exists("a")
    now[0] = NOW + KEEP
    await service.discard_expired()
    assert not adapter.exists("a")
    assert adapter.exists("b")
