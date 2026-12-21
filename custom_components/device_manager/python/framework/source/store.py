"""Was ``SourceFile`` von HAs ``Store`` braucht (Class Scheme.md, 3.9).
Strukturelles Interface (C#: ``interface IStore``).
HAs ``Store`` und ``StoreSourceFile`` erfüllen es, ohne zu erben;
Tests übergeben einen Test-Store.
"""

from collections.abc import Callable
from typing import Protocol

from ..converter import JsonValueType


class Store(Protocol):
    """Was ``SourceFile`` von HAs ``Store`` braucht (Class Scheme.md, 3.9)."""

    # methods
    # region
    async def async_load(self) -> dict[str, JsonValueType] | None:
        """Ganze Datei lesen; ``None``, wenn es sie nicht gibt."""

    def async_delay_save(self, data_func: Callable[[], dict[str, JsonValueType]], delay: float) -> None:
        """Nach ``delay`` Sekunden den dann aktuellen Stand schreiben; jeder Aufruf startet neu."""

    async def async_save(self, data: dict[str, JsonValueType]) -> None:
        """Sofort schreiben."""
    # endregion
