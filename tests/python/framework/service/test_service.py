"""Tests für den Rahmen von Service und Sync (Class Scheme.md, 1.11, 3.3, 3.8)."""

import asyncio

import pytest

from custom_components.device_manager.python.framework.error import ErrorRule
from custom_components.device_manager.python.framework.service import Service
from custom_components.device_manager.python.framework.sync import Sync


class SyncLogging(Sync):
    """Test-Sync, schreibt seinen Lauf ins gemeinsame Protokoll."""

    def __init__(self, *,
                 log: list[str],
                 name: str) -> None:
        self._log = log
        self._name = name

    async def run(self) -> None:
        self._log.append(self._name)


class ServiceTest(Service):
    """Test-Service mit einer ändernden Methode."""

    async def change(self,
                     log: list[str],
                     name: str,
                     fail: bool = False) -> None:
        async def work() -> None:
            log.append(f"{name} start")
            await asyncio.sleep(0)
            if fail:
                raise ErrorRule(code="test",
                                message="Regel verletzt")
            log.append(f"{name} end")
        await self._run(work)

    async def create(self, log: list[str]) -> str:
        async def work() -> str:
            log.append("create")
            return "new_id"
        return await self._run(work)

    async def handle(self,
                     log: list[str],
                     changed: bool) -> None:
        async def work() -> bool:
            log.append("handle")
            return changed
        await self._run_if_changed(work)


def make_service(log: list[str]) -> ServiceTest:
    return ServiceTest(lock=asyncio.Lock(),
                       syncs=(SyncLogging(log=log, name="sync_a"),
                              SyncLogging(log=log, name="sync_b")),
                       notify_updated=lambda: log.append("event"))


async def test_run_calls_work_then_syncs_in_order_then_event() -> None:
    log: list[str] = []
    await make_service(log).change(log, "work")
    assert log == ["work start", "work end", "sync_a", "sync_b", "event"]


async def test_run_returns_result_of_work_after_syncs() -> None:
    log: list[str] = []
    assert await make_service(log).create(log) == "new_id"
    assert log == ["create", "sync_a", "sync_b", "event"]


async def test_run_if_changed_skips_syncs_and_event_without_change() -> None:
    log: list[str] = []
    service = make_service(log)
    await service.handle(log, changed=False)
    assert log == ["handle"]
    await service.handle(log, changed=True)
    assert log == ["handle", "handle", "sync_a", "sync_b", "event"]


async def test_error_in_work_skips_syncs_and_event_and_releases_lock() -> None:
    log: list[str] = []
    service = make_service(log)
    with pytest.raises(ErrorRule):
        await service.change(log, "work", fail=True)
    assert log == ["work start"]
    assert not service._lock.locked()  # pylint: disable=protected-access


async def test_lock_runs_one_pass_after_the_other() -> None:
    log: list[str] = []
    service = make_service(log)
    await asyncio.gather(service.change(log, "first"),
                         service.change(log, "second"))
    assert log == ["first start", "first end", "sync_a", "sync_b", "event",
                   "second start", "second end", "sync_a", "sync_b", "event"]
