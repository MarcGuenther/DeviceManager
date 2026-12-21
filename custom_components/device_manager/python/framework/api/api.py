"""Basis der Eingänge für Panel-Befehle (Class Scheme.md, 1.12, 3.10).
Übersetzt WebSocket-Befehle in Service-Aufrufe (C#: ASP.NET-Controller).
Entscheidet nichts und ändert nichts selbst. Den Service bekommt jede
Ableitung per Konstruktor, je Befehl eine Methode mit ``@command``.
"""

from abc import ABC
from collections.abc import Awaitable, Callable

from ..converter import JsonValueType
from ..error import Error
from .connection import Connection, Msg


class Api(ABC):  # noqa: B024 – abstrakt ohne abstrakte Methode, Ableitungen liefern die Befehle
    """Basis der Eingänge für Panel-Befehle (Class Scheme.md, 1.12, 3.10)."""

    # methods
    # region
    async def _answer(self, connection: Connection, msg: Msg, call: Callable[[], Awaitable[JsonValueType]]) -> None:
        """Aufruf ausführen und das Ergebnis senden; bei ``Error`` Code und Text.
        Programmfehler werden nicht gefangen (1.10).
        """
        try:
            result = await call()
        except Error as err:
            connection.send_error(msg["id"], err.code, err.message)
            return
        connection.send_result(msg["id"], result)
    # endregion
