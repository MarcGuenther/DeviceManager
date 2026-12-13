"""Panel-Befehle für Bereiche und Unterbereiche (Class Scheme.md, 2.5, 3.10)."""

from typing import Final

from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_area__service import ServiceArea

_AREA_KEYS: Final = ("name", "icon", "floor_id")
_SUB_KEYS: Final = ("name", "icon", "color")


class ApiArea(Api):
    """``area/create``, ``area/update``, ``area/delete``, ``area/move``,
    ``area/create_sub``, ``area/update_sub``, ``area/delete_sub``.

    Nimmt das heutige Format des Frontends an (flache Nachricht; fehlt ein
    Schlüssel, bleibt der Wert) und übersetzt es in ``values`` des Service.
    ``area_id`` ist bei Unterbereichen deren eigene ID. Die Schemas sind
    vorerst einfache Dictionaries; bei der Anmeldung in HA werden sie zu
    ``vol.Required``/``vol.Optional``.
    """

    def __init__(self, *,
                 service_area: ServiceArea) -> None:
        self._service_area: Final[ServiceArea] = service_area

    @command("area/create", {"name": str, Optional("icon"): str | None, Optional("floor_id"): str | None})
    async def create(self,
                     connection: Connection,
                     msg: Msg) -> None:
        """Antwort: ``{"area_id": …}``."""
        async def call() -> JsonValueType:
            area = await self._service_area.create(name=msg["name"],
                                                   icon=msg.get("icon"),
                                                   floor_id=msg.get("floor_id"))
            return {"area_id": area.id}
        await self._answer(connection,
                           msg,
                           call)

    @command("area/update", {"area_id": str, Optional("name"): str, Optional("icon"): str | None,
                             Optional("floor_id"): str | None})
    async def update(self,
                     connection: Connection,
                     msg: Msg) -> None:
        async def call() -> JsonValueType:
            await self._service_area.update(msg["area_id"],
                                            _values(msg,
                                                    _AREA_KEYS))
            return None
        await self._answer(connection,
                           msg,
                           call)

    @command("area/delete", {"area_id": str, Optional("delete_subs"): bool})
    async def delete(self,
                     connection: Connection,
                     msg: Msg) -> None:
        """``delete_subs`` fehlt = ``True`` (wie heute)."""
        async def call() -> JsonValueType:
            await self._service_area.delete(msg["area_id"],
                                            bool(msg.get("delete_subs", True)))
            return None
        await self._answer(connection,
                           msg,
                           call)

    @command("area/move", {"area_id": str, "parent_id": str | None, Optional("floor_id"): str | None})
    async def move(self,
                   connection: Connection,
                   msg: Msg) -> None:
        """``floor_id`` fehlt = Etage bleibt."""
        async def call() -> JsonValueType:
            await self._service_area.move(msg["area_id"],
                                          msg.get("parent_id"),
                                          _values(msg,
                                                  ("floor_id",)))
            return None
        await self._answer(connection,
                           msg,
                           call)

    @command("area/create_sub", {"parent_id": str, "name": str, Optional("icon"): str | None,
                                 Optional("color"): str | None})
    async def create_sub(self,
                         connection: Connection,
                         msg: Msg) -> None:
        """Antwort: ``{"area_id": …}`` mit der eigenen ID des Unterbereichs."""
        async def call() -> JsonValueType:
            sub_area = await self._service_area.create_sub(parent_id=msg["parent_id"],
                                                           name=msg["name"],
                                                           icon=msg.get("icon"),
                                                           color=msg.get("color"))
            return {"area_id": sub_area.id}
        await self._answer(connection,
                           msg,
                           call)

    @command("area/update_sub", {"area_id": str, Optional("name"): str, Optional("icon"): str | None,
                                 Optional("color"): str | None})
    async def update_sub(self,
                         connection: Connection,
                         msg: Msg) -> None:
        async def call() -> JsonValueType:
            await self._service_area.update_sub(msg["area_id"],
                                                _values(msg,
                                                        _SUB_KEYS))
            return None
        await self._answer(connection,
                           msg,
                           call)

    @command("area/delete_sub", {"area_id": str})
    async def delete_sub(self,
                         connection: Connection,
                         msg: Msg) -> None:
        async def call() -> JsonValueType:
            await self._service_area.delete_sub(msg["area_id"])
            return None
        await self._answer(connection,
                           msg,
                           call)


def _values(msg: Msg,
            keys: tuple[str, ...]) -> dict[str, JsonValueType]:
    """Vorhandene Schlüssel übernehmen; fehlende bleiben unverändert."""
    return {key: msg[key] for key in keys if key in msg}
