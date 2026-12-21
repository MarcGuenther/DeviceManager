"""Info eines fremden Geräts, überschrieben (Class Scheme.md, 3.5).
``value`` ist der Sollwert, ``original`` der Wert der Integration.
"""

from dataclasses import dataclass
from typing import override

from . import info_integration
from .info import Info


@dataclass(frozen=True, slots=True)
class InfoOverridden(Info):
    """Info eines fremden Geräts, überschrieben (Class Scheme.md, 3.5)."""

    # member
    # region
    original: str | None
    # endregion

    # getter
    # region
    @property
    @override
    def can_reset(self) -> bool:
        return True
    # endregion

    # methods
    # region
    @override
    def set_value(self, value: str | None) -> Info:
        """Gleich dem Original → nicht mehr überschrieben (wie heute)."""
        if value == self.original: return self.reset()
        return InfoOverridden(value, original=self.original)

    @override
    def reset(self) -> Info:
        return info_integration.InfoIntegration(self.original)

    def accept_external(self, new: str | None) -> Info:
        """Die Integration hat den Wert geändert: ``new`` wird zum Original.
        Ist ``new`` gleich dem Sollwert (z. B. unsere eigene Änderung, von HA
        als Event gemeldet), ändert sich nichts.
        """
        if new == self.value: return self
        return InfoOverridden(self.value, original=new)
    # endregion
