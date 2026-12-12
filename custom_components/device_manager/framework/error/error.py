"""Basis aller fachlichen Fehler (Class Scheme.md, 1.10)."""

from abc import ABC
from typing import Final


class Error(Exception, ABC):  # noqa: B024 – abstrakt ohne abstrakte Methode, nur Ableitungen werden geworfen
    """Fachlicher Fehler mit Code fürs Panel und Text zur Anzeige.

    Ableitungen fügen keine Member hinzu, sie unterscheiden nur die Art.
    Gefangen wird nur an den Eingängen (Api, Listener).
    """

    def __init__(self, *,
                 code: str,
                 message: str) -> None:
        super().__init__(message)
        self.code: Final[str] = code
        self.message: Final[str] = message
