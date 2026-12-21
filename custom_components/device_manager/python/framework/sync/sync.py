"""Basis aller Syncs (Class Scheme.md, 1.11, 3.8).
Gleicht HA an unsere Daten an (Reconciliation).
Ablauf: Soll ermitteln, Ist lesen, nur Unterschiede schreiben.
Kein Eingang und kein eigener Rahmen: Ihn startet nur ``Service._run()``.
Idempotent: Ein zweiter Lauf direkt danach ändert nichts.
Fehler laufen nach oben durch (1.10); ins Log schreibt der Eingang.
Die SaveLoadAdapter bekommt jede Ableitung per Konstruktor.
"""

from abc import ABC, abstractmethod


class Sync(ABC):
    """Basis aller Syncs (Class Scheme.md, 1.11, 3.8)."""

    # methods
    # region
    @abstractmethod
    async def run(self) -> None:
        """Einen vollständigen Abgleich ausführen."""
    # endregion
