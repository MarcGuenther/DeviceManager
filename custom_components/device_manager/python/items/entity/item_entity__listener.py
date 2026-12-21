"""Hört auf Änderungen an HAs Entitäten (Class Scheme.md, 1.12, 2.3, 3.11).
``remove`` → ``handle_removed``, ``create`` → ``handle_returned``,
``update`` mit Info-Schlüsseln → ``handle_info_changed``.
HA nennt die sichtbare ``entity_id``; in ``changes`` stehen die alten
Werte, die neuen liest der Service selbst.
"""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_entity__member_key import EntityMemberKey
from .item_entity__service import ServiceEntity


class ListenerEntity(Listener):
    """Hört auf Änderungen an HAs Entitäten (Class Scheme.md, 1.12, 2.3, 3.11)."""

    # member
    # region
    _EVENT: Final = "entity_registry_updated"
    _INFO_KEYS: Final = {key.name: key for key in EntityMemberKey.INFOS}
    # endregion

    # new
    # region
    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_entity: ServiceEntity) -> None:
        """``bus`` liefert die Events, ``service_entity`` verarbeitet Änderungen an Entitäten.
        ``create_task`` gehört zu ``Listener``.
        """
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_entity: Final[ServiceEntity] = service_entity
    # endregion

    # methods
    # region
    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(self._EVENT, self._on_entity_registry_updated))

    def _on_entity_registry_updated(self, event: Event) -> None:
        """Je nach ``action`` die passende Methode des Service aufrufen."""
        entity_id = event.data.get("entity_id")
        if not isinstance(entity_id, str): return
        match event.data.get("action"):
            case "remove":
                self._call(self._service_entity.handle_removed)
            case "create":
                self._call(lambda: self._service_entity.handle_returned(entity_id))
            case "update":
                changes = event.data.get("changes") or {}
                keys = [key for name, key in self._INFO_KEYS.items() if name in changes]
                if keys:
                    self._call(lambda: self._service_entity.handle_info_changed(entity_id, keys))
    # endregion
