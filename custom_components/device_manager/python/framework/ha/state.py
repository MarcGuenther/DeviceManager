"""Was wir von HAs ``State`` lesen (Class Scheme.md, 2.7).
Strukturelles Interface (C#: ``interface IState``), nur lesend.
HAs ``homeassistant.core.State`` erfüllt es ohne zu erben; Properties statt
Felder, damit auch HAs ``ReadOnlyDict`` passt (nur lesend = kovariant).
"""

from collections.abc import Mapping
from typing import Any, Protocol


class State(Protocol):
    """Was wir von HAs ``State`` lesen (Class Scheme.md, 2.7)."""

    # getter
    # region
    @property
    def entity_id(self) -> str:
        """z. B. ``person.anna``."""

    @property
    def attributes(self) -> Mapping[str, Any]:
        """Attribute der Entität; Werte ungeprüft aus HA."""
    # endregion
