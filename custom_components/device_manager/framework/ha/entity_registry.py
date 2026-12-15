"""Was wir von HAs ``EntityRegistry`` brauchen (Class Scheme.md, 2.3).
Strukturelles Interface (C#: ``interface IEntityRegistry``).
HAs ``entity_registry.async_get(hass)`` erfüllt es ohne zu erben.
``entities`` ist nach der sichtbaren ``entity_id`` geordnet;
``async_get`` nimmt sichtbare ID oder Registry-ID, ``async_update_entity``
nur die sichtbare. Ungültige Werte → ``ValueError``.
``entity_category`` geben wir als Text; HA verlangt ein
``EntityCategory`` und lehnt Text ab, deshalb übersetzt
``EntityRegistryHa`` (in HA getestet, 0.19.0). Bei ``disabled_by`` von
Geräten nimmt HA den Text an.
"""

from collections.abc import Mapping
from typing import Protocol

from .entity_entry import EntityEntry


class EntityRegistry(Protocol):
    """Was wir von HAs ``EntityRegistry`` brauchen (Class Scheme.md, 2.3)."""

    # getter
    # region
    @property
    def entities(self) -> Mapping[str, EntityEntry]:
        """Alle Entitäten, sichtbare ID → Eintrag."""
    # endregion

    # methods
    # region
    def async_get(self, entity_id: str) -> EntityEntry | None:
        """Entität zur sichtbaren ID oder Registry-ID, sonst ``None``."""

    def async_update_entity(self,
                            entity_id: str,
                            *,
                            device_id: str | None = ...,
                            entity_category: str | None = ...,
                            labels: set[str] = ...) -> EntityEntry:
        """Nur übergebene Werte ändern sich."""
    # endregion
