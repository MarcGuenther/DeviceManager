"""``EntityRegistry`` über HAs Entitäten-Registry (Class Scheme.md, 2.3, 3.12).

Nur mit HA prüfbar (Testebene 3); deshalb nicht im Paket exportiert.
"""

from collections.abc import Mapping
from typing import Any, Final

from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from .entity_entry import EntityEntry


class EntityRegistryHa:
    """Erfüllt ``EntityRegistry`` ohne zu erben; reicht alles an HA weiter.

    Einzige Übersetzung: HA verlangt für ``entity_category`` ein
    ``EntityCategory`` und lehnt den Text ab (in HA getestet, 0.19.0). Die
    Items und SaveLoadAdapter bleiben beim Text und damit ohne HA testbar.
    """

    def __init__(self, *,
                 hass: HomeAssistant) -> None:
        self._registry: Final[Any] = er.async_get(hass)

    @property
    def entities(self) -> Mapping[str, EntityEntry]:
        entities: Mapping[str, EntityEntry] = self._registry.entities
        return entities

    def async_get(self, entity_id: str) -> EntityEntry | None:
        entry: EntityEntry | None = self._registry.async_get(entity_id)
        return entry

    def async_update_entity(self,
                            entity_id: str,
                            **values: Any) -> EntityEntry:
        category = values.get("entity_category")
        if category is not None:
            values["entity_category"] = EntityCategory(category)
        entry: EntityEntry = self._registry.async_update_entity(entity_id,
                                                                **values)
        return entry
