"""Was wir von HAs ``EventBus`` (``hass.bus``) brauchen (Class Scheme.md, 3.11)."""

from collections.abc import Callable
from typing import Protocol

from .event import Event


class EventBus(Protocol):
    """Strukturelles Interface (C#: ``interface IEventBus``).

    ``hass.bus`` erfüllt es ohne zu erben; Tests übergeben einen Test-Bus.
    """

    def async_listen(self,
                     event_type: str,
                     listener: Callable[[Event], None]) -> Callable[[], None]:
        """Auf ``event_type`` hören; liefert die Abmelde-Funktion."""
