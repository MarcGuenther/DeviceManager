"""Panel-Befehl für alle Daten (Class Scheme.md, 3.10)."""

from typing import Final

from ..framework.api import Api, Connection, Msg, command
from ..framework.converter import JsonValueType
from .service_panel import ServicePanel


class ApiPanel(Api):
    """``data`` liefert alles, was das Panel anzeigt (heute ``device_manager/data``)."""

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
