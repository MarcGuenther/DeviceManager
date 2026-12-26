"""Panel-Befehle für Geräte.
Alle heutigen ``device/…``-Befehle im heutigen Format.
``null`` oder ``"unassigned"`` heißt bei Kategorie, Person und Bereich
„nichts zugeordnet“. Die Schemas sind vorerst einfache Dictionaries; bei
der Anmeldung in HA werden sie zu ``vol.Required``/``vol.Optional`` mit
den heutigen Längenprüfungen.
"""

from typing import Final

from ...const import UNASSIGNED_ID
from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_device__service import ServiceDevice


class ApiDevice(Api):
    """Panel-Befehle für Geräte."""

    # new
    # region
    def __init__(self, *, service_device: ServiceDevice) -> None:
        """``service_device`` führt die Befehle aus."""
        self._service_device: Final[ServiceDevice] = service_device
    # endregion

    # methods
    # region
    @command("device/assign", {"device_ids": list, "category_id": str | None})
    async def assign_category(self, connection: Connection, msg: Msg) -> None:
        """Kategorie zuordnen oder die Zuordnung entfernen."""
        async def call() -> JsonValueType:
            await self._service_device.assign_category(msg["device_ids"], _chosen(msg["category_id"]))
            return None
        await self._answer(connection, msg, call)

    @command("device/assign_person", {"device_ids": list, "person_id": str | None})
    async def assign_person(self, connection: Connection, msg: Msg) -> None:
        """Besitzer zuordnen oder die Zuordnung entfernen."""
        async def call() -> JsonValueType:
            await self._service_device.assign_person(msg["device_ids"], _chosen(msg["person_id"]))
            return None
        await self._answer(connection, msg, call)

    @command("device/set_area", {"device_ids": list, "area_id": str | None})
    async def set_area(self, connection: Connection, msg: Msg) -> None:
        """Haupt- oder Unterbereich setzen oder den Bereich entfernen."""
        async def call() -> JsonValueType:
            await self._service_device.set_area(msg["device_ids"], _chosen(msg["area_id"]))
            return None
        await self._answer(connection, msg, call)

    @command("device/set_labels", {"device_ids": list, Optional("add"): list, Optional("remove"): list})
    async def set_labels(self, connection: Connection, msg: Msg) -> None:
        """Labels anhängen (``add``) und abnehmen (``remove``)."""
        async def call() -> JsonValueType:
            await self._service_device.set_labels(msg["device_ids"],
                                                  frozenset(msg.get("add", [])),
                                                  frozenset(msg.get("remove", [])))
            return None
        await self._answer(connection, msg, call)

    @command("device/create", {"name": str,
                               Optional("manufacturer"): str | None,
                               Optional("model"): str | None,
                               Optional("entry_type"): str | None,
                               Optional("category_id"): str | None,
                               Optional("area_id"): str | None,
                               Optional("person_id"): str | None,
                               Optional("label_id"): str | None})
    async def create(self, connection: Connection, msg: Msg) -> None:
        """Eigenes Gerät anlegen; Antwort: ``{"device_id": …}``."""
        async def call() -> JsonValueType:
            device = await self._service_device.create_own(name=msg["name"],
                                                           manufacturer=_text(msg.get("manufacturer")),
                                                           model=_text(msg.get("model")),
                                                           entry_type=_text(msg.get("entry_type")),
                                                           category_id=_chosen(msg.get("category_id")),
                                                           area_id=_chosen(msg.get("area_id")),
                                                           person_id=_chosen(msg.get("person_id")),
                                                           label_id=_chosen(msg.get("label_id")))
            return {"device_id": device.id}
        await self._answer(connection, msg, call)

    @command("device/delete", {"device_id": str})
    async def delete(self, connection: Connection, msg: Msg) -> None:
        """Eigenes Gerät löschen."""
        async def call() -> JsonValueType:
            await self._service_device.delete(msg["device_id"])
            return None
        await self._answer(connection, msg, call)

    @command("device/merge", {"source_ids": list, "target_id": str})
    async def merge(self, connection: Connection, msg: Msg) -> None:
        """Geräte ``source_ids`` in ``target_id`` zusammenfassen."""
        async def call() -> JsonValueType:
            await self._service_device.merge(msg["target_id"], msg["source_ids"])
            return None
        await self._answer(connection, msg, call)

    @command("device/unmerge", {"device_id": str})
    async def unmerge(self, connection: Connection, msg: Msg) -> None:
        """Zusammenfassen aufheben."""
        async def call() -> JsonValueType:
            await self._service_device.unmerge(msg["device_id"])
            return None
        await self._answer(connection, msg, call)

    @command("device/update_info", {"device_id": str,
                                    "key": str,
                                    Optional("value"): str | None,
                                    Optional("reset"): bool})
    async def update_info(self, connection: Connection, msg: Msg) -> None:
        """``key`` ist ``name``, ``via_device_id``, ``entry_type`` oder eine Geräteinformation.
        ``reset`` entfernt den eigenen Wert.
        """
        async def call() -> JsonValueType:
            await self._service_device.update_info(msg["device_id"],
                                                   msg["key"],
                                                   _text(msg.get("value")),
                                                   bool(msg.get("reset", False)))
            return None
        await self._answer(connection, msg, call)

    @command("device/set_description", {"device_id": str, Optional("description"): str | None})
    async def set_description(self, connection: Connection, msg: Msg) -> None:
        """Beschreibung setzen; leer = keine."""
        async def call() -> JsonValueType:
            await self._service_device.set_description(msg["device_id"], msg.get("description"))
            return None
        await self._answer(connection, msg, call)
    # endregion


def _chosen(value: str | None) -> str | None:
    """``null`` und „Nicht zugeordnet“ heißen: nichts."""
    return None if value in (None, UNASSIGNED_ID) else value


def _text(value: str | None) -> str | None:
    """Ohne Leerraum außen; leer = ``None`` (wie heute)."""
    return (value or "").strip() or None
