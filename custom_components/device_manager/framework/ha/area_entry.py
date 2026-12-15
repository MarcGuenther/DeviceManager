"""Was wir von HAs ``AreaEntry`` lesen (Class Scheme.md, 2.5).
Strukturelles Interface (C#: ``interface IAreaEntry``), nur lesend.
HAs ``area_registry.AreaEntry`` (eingefrorene Dataclass) erfüllt es;
Properties statt Felder, damit es kovariant bleibt.
"""

from typing import Protocol


class AreaEntry(Protocol):
    """Was wir von HAs ``AreaEntry`` lesen (Class Scheme.md, 2.5)."""

    # getter
    # region
    @property
    def id(self) -> str:
        """Feste ID des Bereichs in HA."""

    @property
    def name(self) -> str:
        """Angezeigter Name."""

    @property
    def icon(self) -> str | None:
        """Icon, z. B. ``mdi:sofa``."""

    @property
    def floor_id(self) -> str | None:
        """Etage des Bereichs oder ``None``."""
    # endregion
