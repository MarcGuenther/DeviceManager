"""Basis aller Syncs.
Gleicht HA an unsere Daten an (Reconciliation).
Ablauf: Soll ermitteln, Ist lesen, nur Unterschiede schreiben.
Kein Eingang und kein eigener Rahmen: Ihn startet nur ``Service._run()``.
Idempotent: Ein zweiter Lauf direkt danach ändert nichts.
Fehler laufen nach oben durch; ins Log schreibt der Eingang.
Die SaveLoadAdapter bekommt jede Ableitung per Konstruktor.
"""

from abc import ABC, abstractmethod


class Sync(ABC):
    """Basis aller Syncs."""

    # methods
    # region
    @abstractmethod
    async def run(self) -> None:
        """Einen vollständigen Abgleich ausführen."""
    # endregion
