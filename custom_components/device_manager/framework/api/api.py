"""Basis der Eingänge für Panel-Befehle (Class Scheme.md, 1.12, 3.10)."""

from abc import ABC
from collections.abc import Awaitable, Callable

from ..converter import JsonValueType
from ..error import Error
from .connection import Connection, Msg


class Api(ABC):  # noqa: B024 – abstrakt ohne abstrakte Methode, Ableitungen liefern die Befehle
    """Übersetzt WebSocket-Befehle in Service-Aufrufe (C#: ASP.NET-Controller).

    Entscheidet nichts und ändert nichts selbst. Den Service bekommt jede
    Ableitung per Konstruktor, je Befehl eine Methode mit ``@command``.
    """

    async def _answer(self,
                      connection: Connection,
                      msg: Msg,
                      call: Callable[[], Awaitable[JsonValueType]]) -> None:
        """Service aufrufen → ``send_result``; bei ``Error`` ``send_error`` mit Code und Text.

        Programmfehler werden nicht gefangen (1.10).
        """
        try:
            result = await call()
        except Error as err:
            connection.send_error(msg["id"],
                                  err.code,
                                  err.message)
            return
        connection.send_result(msg["id"],
                               result)
