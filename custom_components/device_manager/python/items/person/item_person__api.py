"""Panel-Befehle für Personen (Class Scheme.md, 2.7, 3.10).
``person/update``.
Nimmt das heutige Format des Frontends an (``icon`` ist unser eigenes Icon)
und übersetzt es in ``values`` des Service. Fehlt ein Schlüssel, bleibt der
Wert; ``""``/``null`` = keins.
"""

from typing import Final

from ...framework.api import Api, Connection, Msg, Optional, command
from ...framework.converter import JsonValueType
from .item_person__member_key import PersonMemberKey
from .item_person__service import ServicePerson


class ApiPerson(Api):
    """Panel-Befehle für Personen (Class Scheme.md, 2.7, 3.10)."""

    # member
    # region
    _MSG_TO_VALUE: Final = {"color": PersonMemberKey.COLOR.name,
                            "icon": PersonMemberKey.OWN_ICON.name}
    """Schlüssel in der Nachricht → Schlüssel in ``values``."""
    # endregion

    # new
    # region
    def __init__(self, *, service_person: ServicePerson) -> None:
        """``service_person`` führt die Befehle aus."""
        self._service_person: Final[ServicePerson] = service_person
    # endregion

    # methods
    # region
    @command("person/update", {"person_id": str, Optional("color"): str | None, Optional("icon"): str | None})
    async def update(self, connection: Connection, msg: Msg) -> None:
        """Farbe und eigenes Icon; fehlt ein Schlüssel, bleibt der Wert."""
        async def call() -> JsonValueType:
            values: dict[str, JsonValueType] = {value_key: msg[msg_key]
                                                for msg_key, value_key in self._MSG_TO_VALUE.items()
                                                if msg_key in msg}
            await self._service_person.update(msg["person_id"], values)
            return None
        await self._answer(connection, msg, call)
    # endregion
