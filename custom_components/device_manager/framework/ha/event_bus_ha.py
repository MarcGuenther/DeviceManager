"""``EventBus`` über ``hass.bus`` (Class Scheme.md, 3.11).
Nur mit HA prüfbar (Testebene 3); deshalb nicht im Paket exportiert.
Erfüllt ``EventBus`` ohne zu erben.
HA ruft einen Listener ohne ``@callback`` in einem fremden Thread auf;
von dort darf er keine Tasks anlegen. Deshalb wird jeder Listener hier
als ``callback`` angemeldet und läuft in der Event-Loop.
"""

from collections.abc import Callable
from typing import Final

from homeassistant.core import Event as HaEvent
from homeassistant.core import HomeAssistant, callback

from .event import Event


class EventBusHa:
    """``EventBus`` über ``hass.bus`` (Class Scheme.md, 3.11)."""

    # new
    # region
    def __init__(self, *, hass: HomeAssistant) -> None:
        """``hass`` ist das laufende Home Assistant; gehört wird auf ``hass.bus``."""
        self._hass: Final[HomeAssistant] = hass
    # endregion

    # methods
    # region
    def async_listen(self, event_type: str, listener: Callable[[Event], None]) -> Callable[[], None]:
        """Auf ``event_type`` hören; liefert die Abmelde-Funktion."""
        @callback  # type: ignore[untyped-decorator]  # HA ist für mypy Any
        def in_loop(event: HaEvent) -> None:
            listener(event)
        unsubscribe: Callable[[], None] = self._hass.bus.async_listen(event_type, in_loop)
        return unsubscribe
    # endregion
