"""Info eines eigenen Geräts (Class Scheme.md, 3.5)."""

from dataclasses import dataclass
from typing import override

from .info import Info


@dataclass(frozen=True, slots=True)
class InfoOwn(Info):
    """Alle Werte hat der Nutzer eingetragen; es gibt kein Original."""

    @property
    @override
    def can_reset(self) -> bool:
        return False

    @override
    def set_value(self, value: str | None) -> Info:
        return InfoOwn(value)

    @override
    def reset(self) -> Info:
        return self
