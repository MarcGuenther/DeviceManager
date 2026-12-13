"""Panel-Befehle für Labels (Class Scheme.md, 2.8, 3.10)."""

from typing import Final

from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_label__service import ServiceLabel

_VALUE_KEYS: Final = ("name", "icon", "color", "description")


class ApiLabel(Api):
    """``label/create``, ``label/update``, ``label/delete``.

    Nimmt das heutige Format des Frontends an (flache Nachricht; fehlt ein
    Wert oder ist er ``null``, bleibt er; ``""`` entfernt ihn) und übersetzt
    es in ``values`` des Service. Die Schemas sind vorerst einfache
    Dictionaries; bei der Anmeldung in HA werden sie zu ``vol.Required``/
    ``vol.Optional`` mit den heutigen Prüfungen (``COLOR_SCHEMA``,
    ``DESCRIPTION_SCHEMA``).
    """

    def __init__(self, *,
                 service_label: ServiceLabel) -> None:
        self._service_label: Final[ServiceLabel] = service_label

    @command("label/create", {"name": str, Optional("icon"): str | None, Optional("color"): str | None,
                              Optional("description"): str | None})
    async def create(self,
                     connection: Connection,
                     msg: Msg) -> None:
        """Antwort: ``{"label_id": …}`` (HA vergibt die ID)."""
        async def call() -> JsonValueType:
            label = await self._service_label.create(name=msg["name"],
                                                     icon=msg.get("icon") or None,
                                                     color=msg.get("color") or None,
                                                     description=msg.get("description") or None)
            return {"label_id": label.id}
        await self._answer(connection,
                           msg,
                           call)

    @command("label/update", {"label_id": str, Optional("name"): str, Optional("icon"): str | None,
                              Optional("color"): str | None, Optional("description"): str | None})
    async def update(self,
                     connection: Connection,
                     msg: Msg) -> None:
        async def call() -> JsonValueType:
            await self._service_label.update(msg["label_id"],
                                             _values(msg))
            return None
        await self._answer(connection,
                           msg,
                           call)

    @command("label/delete", {"label_id": str})
    async def delete(self,
                     connection: Connection,
                     msg: Msg) -> None:
        async def call() -> JsonValueType:
            await self._service_label.delete(msg["label_id"])
            return None
        await self._answer(connection,
                           msg,
                           call)


def _values(msg: Msg) -> dict[str, JsonValueType]:
    """``null`` oder fehlend → unverändert; ``""`` → ``None`` (entfernen), außer beim Namen."""
    values: dict[str, JsonValueType] = {}
    for key in _VALUE_KEYS:
        value = msg.get(key)
        if value is not None:
            values[key] = value if key == "name" else value or None
    return values
