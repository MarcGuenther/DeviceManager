"""Tests für Listener (Class Scheme.md, 3.11)."""

import asyncio
import logging
from collections.abc import Coroutine
from typing import Any

import pytest

from custom_components.device_manager.framework.error import ErrorRule
from custom_components.device_manager.framework.listener import Listener, listener as listener_module


class ListenerSample(Listener):
    """Test-Listener: meldet ein Schein-Event an, sammelt seine Tasks."""

    def __init__(self) -> None:
        self.tasks: list[asyncio.Task[None]] = []
        self.unsubscribed = 0
        self.calls: list[str] = []
        super().__init__(create_task=self._collect)

    def _collect(self, coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        self.tasks.append(task)
        return task

    def start(self) -> None:
        self._unsubscribes.append(self._unsubscribe)

    def _unsubscribe(self) -> None:
        self.unsubscribed += 1

    def on_event(self,
                 name: str,
                 fail: bool = False) -> None:
        async def call() -> None:
            if fail:
                raise ErrorRule(code="test",
                                message="Regel verletzt")
            self.calls.append(name)
        self._call(call)

    def on_event_delayed(self, name: str) -> None:
        async def call() -> None:
            self.calls.append(name)
        self._call_delayed("key",
                           call)


@pytest.fixture(autouse=True)
def short_delay(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(listener_module, "_DELAY", 0.01)


async def test_call_runs_service_as_task() -> None:
    listener = ListenerSample()
    listener.on_event("a")
    await asyncio.gather(*listener.tasks)
    assert listener.calls == ["a"]


async def test_call_logs_error_as_warning(caplog: pytest.LogCaptureFixture) -> None:
    listener = ListenerSample()
    with caplog.at_level(logging.WARNING):
        listener.on_event("a", fail=True)
        await asyncio.gather(*listener.tasks)
    assert "Regel verletzt" in caplog.text
    assert not listener.calls


async def test_call_delayed_with_same_key_gives_one_call() -> None:
    listener = ListenerSample()
    listener.on_event_delayed("first")
    listener.on_event_delayed("second")
    await asyncio.sleep(0.05)
    await asyncio.gather(*listener.tasks)
    assert listener.calls == ["second"]


async def test_stop_unsubscribes_and_drops_pending_calls() -> None:
    listener = ListenerSample()
    listener.start()
    listener.on_event_delayed("late")
    listener.stop()
    await asyncio.sleep(0.05)
    assert listener.unsubscribed == 1
    assert not listener.calls
    listener.stop()
    assert listener.unsubscribed == 1
