"""Basis aller fachlichen Fehler (Class Scheme.md, 1.10).
Fachlicher Fehler mit Code fürs Panel und Text zur Anzeige.
Ableitungen fügen keine Member hinzu, sie unterscheiden nur die Art.
Gefangen wird nur an den Eingängen (Api, Listener).
"""

from abc import ABC
from typing import Final


class Error(Exception, ABC):  # noqa: B024 – abstrakt ohne abstrakte Methode, nur Ableitungen werden geworfen
    """Basis aller fachlichen Fehler (Class Scheme.md, 1.10)."""

    # new
    # region
    def __init__(self, *, code: str, message: str) -> None:
        """``code`` ist ein fester Schlüssel (z. B. ``not_found``), ``message`` der Text zur Anzeige."""
        super().__init__(message)
        self.code: Final[str] = code
        self.message: Final[str] = message
    # endregion
