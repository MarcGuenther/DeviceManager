"""Nachrichten an den Nutzer (Class Scheme.md, 3.13).
Strukturelles Interface (C#: ``interface INotifier``).
``NotifierHa`` (eigenes Modul, nicht im Paket exportiert, weil es HA braucht) zeigt die Nachricht als
HA-Benachrichtigung; Tests übergeben einen Test-Notifier. Eine feste
``notification_id`` je Anlass ersetzt die alte Nachricht, statt zu stapeln.
"""

from typing import Protocol


class Notifier(Protocol):
    """Nachrichten an den Nutzer (Class Scheme.md, 3.13)."""

    # methods
    # region
    def notify(self, notification_id: str, title: str, message: str) -> None:
        """Nachricht zeigen oder die mit gleicher ID ersetzen."""

    def dismiss(self, notification_id: str) -> None:
        """Nachricht entfernen."""
    # endregion
