"""Was wir von HAs ``Event`` lesen.
Strukturelles Interface (C#: ``interface IEvent``), nur lesend.
HAs ``homeassistant.core.Event`` erfüllt es ohne zu erben.
"""

from collections.abc import Mapping
from typing import Any, Protocol


class Event(Protocol):
    """Was wir von HAs ``Event`` lesen."""

    # getter
    # region
    @property
    def data(self) -> Mapping[str, Any]:
        """Daten des Events; Werte ungeprüft aus HA."""
    # endregion
