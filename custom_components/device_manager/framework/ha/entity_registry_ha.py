"""``EntityRegistry`` über HAs Entitäten-Registry (Class Scheme.md, 2.3, 3.12).
Nur mit HA prüfbar (Testebene 3); deshalb nicht im Paket exportiert.
Erfüllt ``EntityRegistry`` ohne zu erben; reicht alles an HA weiter.
Einzige Übersetzung: HA verlangt für ``entity_category`` ein
``EntityCategory`` und lehnt den Text ab (in HA getestet, 0.19.0). Die
Items und SaveLoadAdapter bleiben beim Text und damit ohne HA testbar.
"""

from collections.abc import Mapping
from typing import Any, Final

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .entity_entry import EntityEntry


class EntityRegistryHa:
    """``EntityRegistry`` über HAs Entitäten-Registry (Class Scheme.md, 2.3, 3.12)."""

    # getter
    # region
    @property
    def entities(self) -> Mapping[str, EntityEntry]:
        """Alle Entitäten, sichtbare ID → Eintrag."""
        entities: Mapping[str, EntityEntry] = self._registry.entities
        return entities
    # endregion

    # new
    # region
    def __init__(self, *, hass: HomeAssistant) -> None:
        """``hass`` ist das laufende Home Assistant; daraus kommt die Registry."""
        self._registry: Final[Any] = er.async_get(hass)
    # endregion

    # methods
    # region
    def async_get(self, entity_id: str) -> EntityEntry | None:
        """Entität zur sichtbaren ID oder Registry-ID, sonst ``None``."""
        entry: EntityEntry | None = self._registry.async_get(entity_id)
        return entry

    def async_update_entity(self, entity_id: str, **values: Any) -> EntityEntry:
        """Nur übergebene Werte ändern sich; ``entity_category`` als Text."""
        category = values.get("entity_category")
        if category is not None:
            values["entity_category"] = EntityCategory(category)
        entry: EntityEntry = self._registry.async_update_entity(entity_id, **values)
        return entry
    # endregion
