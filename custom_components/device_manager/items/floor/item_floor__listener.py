"""Hört auf Änderungen an HAs Etagen (Class Scheme.md, 1.12, 2.6, 3.11).
Etage angelegt, geändert oder gelöscht → ``ServiceFloor.handle_changed(floor_id)``.
Events ohne ``floor_id`` (``reorder``) bleiben unbeachtet.
"""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_floor__service import ServiceFloor


class ListenerFloor(Listener):
    """Hört auf Änderungen an HAs Etagen (Class Scheme.md, 1.12, 2.6, 3.11)."""

    # member
    # region
    _EVENT: Final = "floor_registry_updated"
    # endregion

    # new
    # region
    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_floor: ServiceFloor) -> None:
        """``bus`` liefert die Events, ``service_floor`` verarbeitet Änderungen an Etagen.
        ``create_task`` gehört zu ``Listener``.
        """
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_floor: Final[ServiceFloor] = service_floor
    # endregion

    # methods
    # region
    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(self._EVENT, self._on_floor_registry_updated))

    def _on_floor_registry_updated(self, event: Event) -> None:
        """Jede Änderung an einer Etage weitergeben."""
        floor_id = event.data.get("floor_id")
        if not isinstance(floor_id, str): return
        self._call(lambda: self._service_floor.handle_changed(floor_id))
    # endregion
