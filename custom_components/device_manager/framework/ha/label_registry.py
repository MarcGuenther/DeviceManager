"""Was wir von HAs ``LabelRegistry`` brauchen (Class Scheme.md, 2.8).
Strukturelles Interface (C#: ``interface ILabelRegistry``).
HAs ``label_registry.async_get(hass)`` erfüllt es ohne zu erben. Die
``async_``-Methoden sind in HA synchron (``@callback``), nur ohne ``await``
im Event-Loop aufrufbar. ``async_create``/``async_update`` werfen
``ValueError``, wenn der Name schon vergeben ist.
"""

from collections.abc import Iterable
from typing import Protocol

from .label_entry import LabelEntry


class LabelRegistry(Protocol):
    """Was wir von HAs ``LabelRegistry`` brauchen (Class Scheme.md, 2.8)."""

    # methods
    # region
    def async_get_label(self, label_id: str) -> LabelEntry | None:
        """Label oder ``None``."""

    def async_list_labels(self) -> Iterable[LabelEntry]:
        """Alle Labels."""

    def async_create(self,
                     name: str,
                     *,
                     color: str | None = None,
                     icon: str | None = None,
                     description: str | None = None) -> LabelEntry:
        """Neues Label; HA vergibt die ID aus dem Namen."""

    def async_update(self,
                     label_id: str,
                     *,
                     color: str | None = ...,
                     description: str | None = ...,
                     icon: str | None = ...,
                     name: str = ...) -> LabelEntry:
        """Nur übergebene Werte ändern sich."""

    def async_delete(self, label_id: str) -> None:
        """Label löschen; HA entfernt es dabei von allen Geräten und Entitäten."""
    # endregion
