"""Hört auf Änderungen an HAs Bereichen (Class Scheme.md, 1.12, 2.5, 3.11).
``remove`` → ``ServiceArea.handle_removed``, ``create``/``update`` → ``handle_changed``.
Events ohne ``area_id`` (``reorder``) bleiben unbeachtet.
"""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_area__service import ServiceArea


class ListenerArea(Listener):
    """Hört auf Änderungen an HAs Bereichen (Class Scheme.md, 1.12, 2.5, 3.11)."""

    # member
    # region
    _EVENT: Final = "area_registry_updated"
    # endregion

    # new
    # region
    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_area: ServiceArea) -> None:
        """``bus`` liefert die Events, ``service_area`` verarbeitet Änderungen an Bereichen.
        ``create_task`` gehört zu ``Listener``.
        """
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_area: Final[ServiceArea] = service_area
    # endregion

    # methods
    # region
    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(self._EVENT, self._on_area_registry_updated))

    def _on_area_registry_updated(self, event: Event) -> None:
        """``remove`` und alle übrigen Änderungen getrennt weitergeben."""
        area_id = event.data.get("area_id")
        if not isinstance(area_id, str): return
        if event.data.get("action") == "remove":
            self._call(lambda: self._service_area.handle_removed(area_id))
        else:
            self._call(lambda: self._service_area.handle_changed(area_id))
    # endregion
