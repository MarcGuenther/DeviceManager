"""Was wir von HAs ``FloorEntry`` lesen (Class Scheme.md, 2.6).
Strukturelles Interface (C#: ``interface IFloorEntry``), nur lesend.
HAs ``floor_registry.FloorEntry`` (eingefrorene Dataclass) erfüllt es;
Properties statt Felder, damit es kovariant bleibt.
"""

from typing import Protocol


class FloorEntry(Protocol):
    """Was wir von HAs ``FloorEntry`` lesen (Class Scheme.md, 2.6)."""

    # getter
    # region
    @property
    def floor_id(self) -> str:
        """Feste ID der Etage in HA."""

    @property
    def name(self) -> str:
        """Angezeigter Name."""

    @property
    def icon(self) -> str | None:
        """Icon, z. B. ``mdi:home-floor-1``."""

    @property
    def level(self) -> int | None:
        """Stockwerk, z. B. ``0`` für das Erdgeschoss."""
    # endregion
