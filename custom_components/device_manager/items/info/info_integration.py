"""Info eines fremden Geräts, nicht überschrieben (Class Scheme.md, 3.5)."""

from dataclasses import dataclass
from typing import override

from . import info_overridden
from .info import Info


@dataclass(frozen=True, slots=True)
class InfoIntegration(Info):
    """Der Wert stammt von der Integration."""

    @property
    @override
    def can_reset(self) -> bool:
        return False

    @override
    def set_value(self, value: str | None) -> Info:
        """Gleich dem Wert der Integration → bleibt unverändert (wie heute)."""
        if value == self.value:
            return self
        return info_overridden.InfoOverridden(value,
                                              original=self.value)

    @override
    def reset(self) -> Info:
        return self
