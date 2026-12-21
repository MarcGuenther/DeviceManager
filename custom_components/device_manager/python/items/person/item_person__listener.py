"""Hört auf Änderungen an Personen in HA (Class Scheme.md, 1.12, 2.7, 3.11).
Nur ``person.*``: gelöscht → ``handle_removed``, neu oder Name/Bild/Icon geändert → ``handle_changed``.
Ein reiner Ortswechsel (``home``/``not_home``) bleibt unbeachtet.
"""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus, State
from ...framework.listener import Listener
from .item_person__service import ServicePerson


class ListenerPerson(Listener):
    """Hört auf Änderungen an Personen in HA (Class Scheme.md, 1.12, 2.7, 3.11)."""

    # member
    # region
    _EVENT: Final = "state_changed"
    _PREFIX: Final = "person."
    _SHOWN: Final = ("friendly_name", "entity_picture", "icon")
    """Attribute, deren Änderung zählt."""
    # endregion

    # new
    # region
    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_person: ServicePerson) -> None:
        """``bus`` liefert die Events, ``service_person`` verarbeitet Änderungen an Personen.
        ``create_task`` gehört zu ``Listener``.
        """
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_person: Final[ServicePerson] = service_person
    # endregion

    # methods
    # region
    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(self._EVENT, self._on_state_changed))

    def _on_state_changed(self, event: Event) -> None:
        """Gelöscht, angelegt oder sichtbar geändert; alles andere übergehen."""
        entity_id = event.data.get("entity_id")
        if not isinstance(entity_id, str) or not entity_id.startswith(self._PREFIX): return
        old: State | None = event.data.get("old_state")
        new: State | None = event.data.get("new_state")
        if new is None:
            if old is not None:
                removed_id = _person_id(old)
                self._call(lambda: self._service_person.handle_removed(removed_id))
            return
        if old is not None and all(old.attributes.get(key) == new.attributes.get(key) for key in self._SHOWN): return
        changed_id = _person_id(new)
        self._call(lambda: self._service_person.handle_changed(changed_id))
    # endregion


def _person_id(state: State) -> str:
    """Attribut ``id``, sonst die Entitäts-ID."""
    return str(state.attributes.get("id") or state.entity_id)
