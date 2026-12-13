"""Hört auf Änderungen an HAs Bereichen (Class Scheme.md, 1.12, 2.5, 3.11)."""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_area__service import ServiceArea

EVENT_AREA_REGISTRY_UPDATED: Final = "area_registry_updated"


class ListenerArea(Listener):
    """``remove`` → ``ServiceArea.handle_removed``, ``create``/``update`` → ``handle_changed``.

    Events ohne ``area_id`` (``reorder``) bleiben unbeachtet.
    """

    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_area: ServiceArea) -> None:
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_area: Final[ServiceArea] = service_area

    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(EVENT_AREA_REGISTRY_UPDATED,
                                                         self._on_area_registry_updated))

    def _on_area_registry_updated(self, event: Event) -> None:
        area_id = event.data.get("area_id")
        if not isinstance(area_id, str):
            return
        if event.data.get("action") == "remove":
            self._call(lambda: self._service_area.handle_removed(area_id))
        else:
            self._call(lambda: self._service_area.handle_changed(area_id))
