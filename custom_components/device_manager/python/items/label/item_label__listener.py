"""Hört auf gelöschte Labels in HA (Class Scheme.md, 1.12, 2.8.3, 3.11).
Label gelöscht → verzögert ``ServiceLabel.handle_removed(label_id)``.
Verzögert, damit HA das Löschen fertig hat (auch an den Geräten), bevor
``SyncLabel`` das gepflegte Label neu anlegt. Anlegen und Ändern bleiben
unbeachtet.
"""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_label__service import ServiceLabel


class ListenerLabel(Listener):
    """Hört auf gelöschte Labels in HA (Class Scheme.md, 1.12, 2.8.3, 3.11)."""

    # member
    # region
    _EVENT: Final = "label_registry_updated"
    # endregion

    # new
    # region
    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_label: ServiceLabel) -> None:
        """``bus`` liefert die Events, ``service_label`` verarbeitet gelöschte Labels.
        ``create_task`` gehört zu ``Listener``.
        """
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_label: Final[ServiceLabel] = service_label
    # endregion

    # methods
    # region
    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(self._EVENT, self._on_label_registry_updated))

    def _on_label_registry_updated(self, event: Event) -> None:
        """Nur gelöschte Labels weitergeben, verzögert."""
        label_id = event.data.get("label_id")
        if event.data.get("action") != "remove" or not isinstance(label_id, str): return
        self._call_delayed(label_id, lambda: self._service_label.handle_removed(label_id))
    # endregion
