"""Panel-Befehle für Labels (Class Scheme.md, 2.8, 3.10).
``label/create``, ``label/update``, ``label/delete``.
Nimmt das heutige Format des Frontends an (flache Nachricht; fehlt ein
Wert oder ist er ``null``, bleibt er; ``""`` entfernt ihn) und übersetzt
es in ``values`` des Service. Die Schemas sind vorerst einfache
Dictionaries; bei der Anmeldung in HA werden sie zu ``vol.Required``/
``vol.Optional`` mit den heutigen Prüfungen (``COLOR_SCHEMA``,
``DESCRIPTION_SCHEMA``).
"""

from typing import Final

from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_label__service import ServiceLabel


class ApiLabel(Api):
    """Panel-Befehle für Labels (Class Scheme.md, 2.8, 3.10)."""

    # member
    # region
    _VALUE_KEYS: Final = ("name", "icon", "color", "description")
    # endregion

    # new
    # region
    def __init__(self, *, service_label: ServiceLabel) -> None:
        """``service_label`` führt die Befehle aus."""
        self._service_label: Final[ServiceLabel] = service_label
    # endregion

    # methods
    # region
    @command("label/create", {"name": str,
                              Optional("icon"): str | None,
                              Optional("color"): str | None,
                              Optional("description"): str | None})
    async def create(self, connection: Connection, msg: Msg) -> None:
        """Neues Label; Antwort: ``{"label_id": …}`` (HA vergibt die ID)."""
        async def call() -> JsonValueType:
            label = await self._service_label.create(name=msg["name"],
                                                     icon=msg.get("icon") or None,
                                                     color=msg.get("color") or None,
                                                     description=msg.get("description") or None)
            return {"label_id": label.id}
        await self._answer(connection, msg, call)

    @command("label/update", {"label_id": str,
                              Optional("name"): str,
                              Optional("icon"): str | None,
                              Optional("color"): str | None,
                              Optional("description"): str | None})
    async def update(self, connection: Connection, msg: Msg) -> None:
        """Fehlt ein Schlüssel oder ist er ``null``, bleibt der Wert; ``""`` entfernt ihn."""
        async def call() -> JsonValueType:
            await self._service_label.update(msg["label_id"], self._values(msg))
            return None
        await self._answer(connection, msg, call)

    @command("label/delete", {"label_id": str})
    async def delete(self, connection: Connection, msg: Msg) -> None:
        """Normales Label löschen."""
        async def call() -> JsonValueType:
            await self._service_label.delete(msg["label_id"])
            return None
        await self._answer(connection, msg, call)

    def _values(self, msg: Msg) -> dict[str, JsonValueType]:
        """``null`` oder fehlend → unverändert; ``""`` → ``None`` (entfernen), außer beim Namen."""
        values: dict[str, JsonValueType] = {}
        for key in self._VALUE_KEYS:
            value = msg.get(key)
            if value is not None:
                values[key] = value if key == "name" else value or None
        return values
    # endregion
