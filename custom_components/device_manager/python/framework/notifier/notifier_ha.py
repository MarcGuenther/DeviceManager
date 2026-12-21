"""Nachrichten als HA-Benachrichtigung (Class Scheme.md, 3.13).
Erfüllt ``Notifier`` ohne zu erben; ``persistent_notification`` in der Seitenleiste von HA.
Nur mit HA prüfbar (Testebene 3).
"""

from typing import Final

from homeassistant.components import persistent_notification
from homeassistant.core import HomeAssistant


class NotifierHa:
    """Nachrichten als HA-Benachrichtigung (Class Scheme.md, 3.13)."""

    # new
    # region
    def __init__(self, *, hass: HomeAssistant) -> None:
        """``hass`` ist das laufende Home Assistant, in dem die Nachricht erscheint."""
        self._hass: Final[HomeAssistant] = hass
    # endregion

    # methods
    # region
    def notify(self, notification_id: str, title: str, message: str) -> None:
        """Nachricht zeigen oder die mit gleicher ID ersetzen."""
        persistent_notification.async_create(self._hass, message, title=title, notification_id=notification_id)

    def dismiss(self, notification_id: str) -> None:
        """Nachricht entfernen."""
        persistent_notification.async_dismiss(self._hass, notification_id)
    # endregion
