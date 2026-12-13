"""Panel-Befehl für alle Daten (Class Scheme.md, 3.10)."""

from typing import Final

from ..framework.api import Api, Connection, Msg, command
from ..framework.converter import JsonValueType
from .service_panel import ServicePanel


class ApiPanel(Api):
    """``data`` liefert alles, was das Panel anzeigt; ``overrides/overview`` die ⇄-Übersicht."""

    def __init__(self, *,
                 service_panel: ServicePanel) -> None:
        self._service_panel: Final[ServicePanel] = service_panel

    @command("data", {})
    async def data(self,
                   connection: Connection,
                   msg: Msg) -> None:
        async def call() -> JsonValueType:
            return await self._service_panel.build()
        await self._answer(connection,
                           msg,
                           call)

    @command("overrides/overview", {})
    async def overview(self,
                       connection: Connection,
                       msg: Msg) -> None:
        """⇄-Übersicht; ``overrides/set_active`` gibt es nicht mehr (Überschreiben ist immer an, 3.14.3)."""
        async def call() -> JsonValueType:
            return await self._service_panel.overview()
        await self._answer(connection,
                           msg,
                           call)
