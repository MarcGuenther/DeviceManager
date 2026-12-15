"""Panel-Befehle für Kategorien (Class Scheme.md, 2.4, 3.10)."""

from typing import Final

from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_category__service import ServiceCategory


class ApiCategory(Api):
    """Panel-Befehle für Kategorien (Class Scheme.md, 2.4, 3.10)."""

    # member
    # region
    _VALUE_KEYS: Final = ("name", "icon", "parent_id", "ha_label", "color")
    _OFFER_PREFIX: Final = "offer_"
    # endregion

    # new
    # region
    def __init__(self, *, service_category: ServiceCategory) -> None:
        """``service_category`` führt die Befehle aus."""
        self._service_category: Final[ServiceCategory] = service_category
    # endregion

    # methods
    # region
    @command("category/create", {"name": str,
                                 Optional("icon"): str | None,
                                 Optional("parent_id"): str | None,
                                 Optional("offer"): dict,
                                 Optional("ha_label"): bool | None,
                                 Optional("color"): str | None})
    async def create(self, connection: Connection, msg: Msg) -> None:
        """Neue Kategorie; Antwort: ``{"category_id": …}``."""
        async def call() -> JsonValueType:
            values = self._values(msg)
            for key in ("name", "icon", "parent_id"):
                values.pop(key, None)
            category = await self._service_category.create(name=msg["name"],
                                                           icon=msg.get("icon"),
                                                           parent_id=msg.get("parent_id"),
                                                           values=values)
            return {"category_id": category.id}
        await self._answer(connection, msg, call)

    @command("category/update", {"category_id": str,
                                 Optional("name"): str,
                                 Optional("icon"): str | None,
                                 Optional("parent_id"): str | None,
                                 Optional("offer"): dict,
                                 Optional("ha_label"): bool | None,
                                 Optional("color"): str | None})
    async def update(self, connection: Connection, msg: Msg) -> None:
        """Fehlt ein Schlüssel, bleibt der Wert; ``parent_id`` verschiebt ans Ende."""
        async def call() -> JsonValueType:
            await self._service_category.update(msg["category_id"], self._values(msg))
            return None
        await self._answer(connection, msg, call)

    @command("category/move", {"category_id": str, "parent_id": str | None, Optional("index"): int | None})
    async def move(self, connection: Connection, msg: Msg) -> None:
        """Unter ``parent_id`` an Stelle ``index``; fehlt ``index``, ans Ende."""
        async def call() -> JsonValueType:
            await self._service_category.move(msg["category_id"], msg["parent_id"], msg.get("index"))
            return None
        await self._answer(connection, msg, call)

    @command("category/delete", {"category_id": str})
    async def delete(self, connection: Connection, msg: Msg) -> None:
        """Kategorie löschen; ihre Unterkategorien und Geräte bleiben erhalten."""
        async def call() -> JsonValueType:
            await self._service_category.delete(msg["category_id"])
            return None
        await self._answer(connection, msg, call)

    def _values(self, msg: Msg) -> dict[str, JsonValueType]:
        """Nur die vorhandenen Schlüssel; aus ``offer: {"areas": x}`` wird ``offer_areas: x``."""
        values: dict[str, JsonValueType] = {key: msg[key] for key in self._VALUE_KEYS if key in msg}
        for view, on in msg.get("offer", {}).items():
            values[self._OFFER_PREFIX + view] = on
        return values
    # endregion
