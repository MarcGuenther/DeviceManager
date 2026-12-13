"""Was wir von HAs ``Event`` lesen (Class Scheme.md, 3.11)."""

from collections.abc import Mapping
from typing import Any, Protocol


class Event(Protocol):
    """Strukturelles Interface (C#: ``interface IEvent``), nur lesend.

    HAs ``homeassistant.core.Event`` erfüllt es ohne zu erben.
    """

    @property
    def data(self) -> Mapping[str, Any]:
        """Daten des Events; Werte ungeprüft aus HA."""
