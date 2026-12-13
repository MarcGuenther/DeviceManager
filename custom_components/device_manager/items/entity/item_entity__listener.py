"""Hört auf Änderungen an HAs Entitäten (Class Scheme.md, 1.12, 2.3, 3.11)."""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_entity__member_key import EntityMemberKey
from .item_entity__service import ServiceEntity

EVENT_ENTITY_REGISTRY_UPDATED: Final = "entity_registry_updated"
_INFO_KEYS: Final = {key.name: key for key in EntityMemberKey.INFOS}


class ListenerEntity(Listener):
    """``remove`` → ``handle_removed``, ``create`` → ``handle_returned``,
    ``update`` mit Info-Schlüsseln → ``handle_info_changed``.

    HA nennt die sichtbare ``entity_id``; in ``changes`` stehen die alten
    Werte, die neuen liest der Service selbst.
    """

    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_entity: ServiceEntity) -> None:
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_entity: Final[ServiceEntity] = service_entity

    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(EVENT_ENTITY_REGISTRY_UPDATED,
                                                         self._on_entity_registry_updated))

    def _on_entity_registry_updated(self, event: Event) -> None:
        entity_id = event.data.get("entity_id")
        if not isinstance(entity_id, str):
            return
        action = event.data.get("action")
        if action == "remove":
            self._call(self._service_entity.handle_removed)
        elif action == "create":
            self._call(lambda: self._service_entity.handle_returned(entity_id))
        elif action == "update":
            changes = event.data.get("changes") or {}
            keys = [key for name, key in _INFO_KEYS.items() if name in changes]
            if keys:
                self._call(lambda: self._service_entity.handle_info_changed(entity_id,
                                                                            keys))
