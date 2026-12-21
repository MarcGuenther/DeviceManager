"""Tests für ListenerSystem (Class Scheme.md, 3.11)."""

import asyncio
from collections.abc import Callable, Coroutine
from typing import Any, override

from custom_components.device_manager.python.framework.error import ErrorRule
from custom_components.device_manager.python.framework.listener import Listener
from custom_components.device_manager.python.framework.listener.listener_system import ListenerSystem


class ListenerTest(Listener):
    def __init__(self, log: list[str]) -> None:
        super().__init__(create_task=asyncio.create_task)
        self.log = log

    @override
    def start(self) -> None:
        self.log.append("start")

    @override
    def stop(self) -> None:
        self.log.append("stop")


class Hook:
    """Ein HA-Zeitpunkt: merkt sich den Rückruf, bis ``fire()``."""

    def __init__(self) -> None:
        self.callback: Callable[[], None] | None = None

    def listen(self, callback: Callable[[], None]) -> Callable[[], None]:
        self.callback = callback

        def unsubscribe() -> None:
            self.callback = None
        return unsubscribe

    def fire(self) -> None:
        assert self.callback is not None
        self.callback()


async def test_start_waits_for_ha_then_listeners_then_apply_then_maintenance() -> None:
    log: list[str] = []
    tasks: list[asyncio.Task[None]] = []

    def create_task(coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task

    async def apply() -> None:
        log.append("apply")

    async def discard() -> None:
        log.append("discard")

    async def failing() -> None:
        raise ErrorRule(code="x", message="geht nicht")
    started, daily = Hook(), Hook()
    system = ListenerSystem(create_task=create_task,
                            listen_started=started.listen,
                            listen_daily=daily.listen,
                            started=(apply,),
                            maintenance=(failing, discard),
                            listeners=(ListenerTest(log),))
    system.start()
    assert log == []
    started.fire()
    await asyncio.gather(*tasks)
    assert log == ["start", "apply", "discard"]
    daily.fire()
    await asyncio.gather(*tasks)
    assert log == ["start", "apply", "discard", "discard"]
    system.stop()
    assert log[-1] == "stop"
    assert started.callback is None and daily.callback is None
