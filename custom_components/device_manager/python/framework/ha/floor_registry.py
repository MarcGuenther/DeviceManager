"""Was wir von HAs ``FloorRegistry`` brauchen (Class Scheme.md, 2.6).
Strukturelles Interface (C#: ``interface IFloorRegistry``).
HAs ``floor_registry.async_get(hass)`` erfüllt es ohne zu erben. Die
``async_``-Methoden sind in HA synchron (``@callback``), nur ohne ``await``
im Event-Loop aufrufbar. ``async_create``/``async_update`` werfen
``ValueError``, wenn der Name schon vergeben ist.
"""

from collections.abc import Iterable
from typing import Protocol

from .floor_entry import FloorEntry


class FloorRegistry(Protocol):
    """Was wir von HAs ``FloorRegistry`` brauchen (Class Scheme.md, 2.6)."""

    # methods
    # region
    def async_get_floor(self, floor_id: str) -> FloorEntry | None:
        """Etage oder ``None``."""

    def async_list_floors(self) -> Iterable[FloorEntry]:
        """Alle Etagen."""

    def async_create(self, name: str, *, icon: str | None = None, level: int | None = None) -> FloorEntry:
        """Neue Etage; HA vergibt die ID aus dem Namen."""

    def async_update(self,
                     floor_id: str,
                     *,
                     icon: str | None = ...,
                     level: int | None = ...,
                     name: str = ...) -> FloorEntry:
        """Nur übergebene Werte ändern sich."""

    def async_delete(self, floor_id: str) -> None:
        """Etage löschen; HA setzt ``floor_id`` seiner Bereiche auf ``None``."""
    # endregion
