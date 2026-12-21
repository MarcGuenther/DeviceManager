"""Was wir von HAs ``LabelEntry`` lesen (Class Scheme.md, 2.8).
Strukturelles Interface (C#: ``interface ILabelEntry``), nur lesend.
HAs ``label_registry.LabelEntry`` (eingefrorene Dataclass) erfüllt es;
Properties statt Felder, damit es kovariant bleibt.
"""

from typing import Protocol


class LabelEntry(Protocol):
    """Was wir von HAs ``LabelEntry`` lesen (Class Scheme.md, 2.8)."""

    # getter
    # region
    @property
    def label_id(self) -> str:
        """Feste ID des Labels in HA."""

    @property
    def name(self) -> str:
        """Angezeigter Name."""

    @property
    def icon(self) -> str | None:
        """Icon, z. B. ``mdi:account``."""

    @property
    def color(self) -> str | None:
        """Farbe aus HAs Palette (z. B. ``red``) oder ``#rrggbb``."""

    @property
    def description(self) -> str | None:
        """Freier Text."""
    # endregion
