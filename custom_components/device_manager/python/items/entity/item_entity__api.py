"""Panel-Befehle für Entitäten (Class Scheme.md, 2.3, 3.10).
Die heutigen ``entity/…``-Befehle im heutigen Format; ``entity_ids`` sind sichtbare IDs.
Die Schemas sind vorerst einfache Dictionaries; bei der Anmeldung in HA
werden sie zu ``vol.Required``/``vol.Optional``.
"""

from typing import Final

from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_entity__service import ServiceEntity


class ApiEntity(Api):
    """Panel-Befehle für Entitäten (Class Scheme.md, 2.3, 3.10)."""

    # new
    # region
    def __init__(self, *, service_entity: ServiceEntity) -> None:
        """``service_entity`` führt die Befehle aus."""
        self._service_entity: Final[ServiceEntity] = service_entity
    # endregion

    # methods
    # region
    @command("entity/move", {"entity_ids": list, "device_id": str})
    async def move(self, connection: Connection, msg: Msg) -> None:
        """Entitäten an ein Gerät hängen."""
        async def call() -> JsonValueType:
            await self._service_entity.move(msg["entity_ids"], msg["device_id"])
            return None
        await self._answer(connection, msg, call)

    @command("entity/set_category", {"entity_ids": list, "category": str | None})
    async def set_category(self, connection: Connection, msg: Msg) -> None:
        """Kategorie setzen; ``null`` = keine."""
        async def call() -> JsonValueType:
            await self._service_entity.set_category(msg["entity_ids"], msg["category"])
            return None
        await self._answer(connection, msg, call)

    @command("entity/set_labels", {"entity_ids": list, Optional("add"): list, Optional("remove"): list})
    async def set_labels(self, connection: Connection, msg: Msg) -> None:
        """Labels anhängen (``add``) und abnehmen (``remove``)."""
        async def call() -> JsonValueType:
            await self._service_entity.set_labels(msg["entity_ids"],
                                                  frozenset(msg.get("add", [])),
                                                  frozenset(msg.get("remove", [])))
            return None
        await self._answer(connection, msg, call)
    # endregion
