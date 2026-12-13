"""Hört auf gelöschte Labels in HA (Class Scheme.md, 1.12, 2.8.3, 3.11)."""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_label__service import ServiceLabel

EVENT_LABEL_REGISTRY_UPDATED: Final = "label_registry_updated"


class ListenerLabel(Listener):
    """Label gelöscht → verzögert ``ServiceLabel.handle_removed(label_id)``.

    Verzögert, damit HA das Löschen fertig hat (auch an den Geräten), bevor
    ``SyncLabel`` das gepflegte Label neu anlegt. Anlegen und Ändern bleiben
    unbeachtet.
    """

    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_label: ServiceLabel) -> None:
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_label: Final[ServiceLabel] = service_label

    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(EVENT_LABEL_REGISTRY_UPDATED,
                                                         self._on_label_registry_updated))

    def _on_label_registry_updated(self, event: Event) -> None:
        label_id = event.data.get("label_id")
        if event.data.get("action") != "remove" or not isinstance(label_id, str):
            return
        self._call_delayed(label_id,
                           lambda: self._service_label.handle_removed(label_id))
