"""Nachrichten an den Nutzer (Class Scheme.md, 3.13)."""

from typing import Protocol


class Notifier(Protocol):
    """Strukturelles Interface (C#: ``interface INotifier``).

    ``NotifierHa`` (kommt mit der Umstellung) zeigt die Nachricht als
    HA-Benachrichtigung; Tests übergeben einen Test-Notifier. Eine feste
    ``notification_id`` je Anlass ersetzt die alte Nachricht, statt zu stapeln.
    """

    def notify(self,
               notification_id: str,
               title: str,
               message: str) -> None:
        """Nachricht zeigen oder die mit gleicher ID ersetzen."""

    def dismiss(self, notification_id: str) -> None:
        """Nachricht entfernen."""
