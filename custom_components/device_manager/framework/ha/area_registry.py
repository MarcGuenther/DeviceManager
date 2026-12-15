"""Was wir von HAs ``AreaRegistry`` brauchen (Class Scheme.md, 2.5).
Strukturelles Interface (C#: ``interface IAreaRegistry``).
HAs ``area_registry.async_get(hass)`` erfüllt es ohne zu erben. Die
``async_``-Methoden sind in HA synchron (``@callback``), nur ohne ``await``
im Event-Loop aufrufbar. ``async_create``/``async_update`` werfen
``ValueError``, wenn der Name schon vergeben ist.
"""

from collections.abc import Iterable
from typing import Protocol

from .area_entry import AreaEntry


class AreaRegistry(Protocol):
    """Was wir von HAs ``AreaRegistry`` brauchen (Class Scheme.md, 2.5)."""

    # methods
    # region
    def async_get_area(self, area_id: str) -> AreaEntry | None:
        """Bereich oder ``None``."""

    def async_list_areas(self) -> Iterable[AreaEntry]:
        """Alle Bereiche."""

    def async_create(self, name: str, *, floor_id: str | None = None, icon: str | None = None) -> AreaEntry:
        """Neuer Bereich; HA vergibt die ID aus dem Namen."""

    def async_update(self,
                     area_id: str,
                     *,
                     floor_id: str | None = ...,
                     icon: str | None = ...,
                     name: str = ...) -> AreaEntry:
        """Nur übergebene Werte ändern sich."""

    def async_delete(self, area_id: str) -> None:
        """Bereich löschen; HA nimmt ihn selbst von Geräten und Entitäten."""
    # endregion
