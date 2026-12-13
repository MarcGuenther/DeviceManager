"""Panel-Befehle für Etagen (Class Scheme.md, 2.6, 3.10)."""

from typing import Final

from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_floor__service import ServiceFloor


class ApiFloor(Api):
    """``floor/create``, ``floor/update``, ``floor/delete``.

    Die Schemas sind vorerst einfache Dictionaries (``voluptuous`` fehlt ohne
    HA); bei der Anmeldung in HA werden sie zu ``vol.Required``/``vol.Optional``.
    """

    def __init__(self, *,
                 service_floor: ServiceFloor) -> None:
        self._service_floor: Final[ServiceFloor] = service_floor

    @command("floor/create", {"name": str, Optional("icon"): str | None, Optional("level"): int | None})
    async def create(self,
                     connection: Connection,
                     msg: Msg) -> None:
        """Antwort: ``{"floor_id": …}`` (HA vergibt die ID)."""
        async def call() -> JsonValueType:
            floor = await self._service_floor.create(name=msg["name"],
                                                     icon=msg.get("icon"),
                                                     level=msg.get("level"))
            return {"floor_id": floor.id}
        await self._answer(connection,
                           msg,
                           call)

    @command("floor/update", {"floor_id": str, "values": dict})
    async def update(self,
                     connection: Connection,
                     msg: Msg) -> None:
        async def call() -> JsonValueType:
            await self._service_floor.update(msg["floor_id"],
                                             msg["values"])
            return None
        await self._answer(connection,
                           msg,
                           call)

    @command("floor/delete", {"floor_id": str})
    async def delete(self,
                     connection: Connection,
                     msg: Msg) -> None:
        async def call() -> JsonValueType:
            await self._service_floor.delete(msg["floor_id"])
            return None
        await self._answer(connection,
                           msg,
                           call)
