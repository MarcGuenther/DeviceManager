"""Was wir von HAs ``ConfigEntries`` brauchen (Class Scheme.md, 2.1, 3.2).
Strukturelles Interface (C#: ``interface IConfigEntries``).
HAs ``hass.config_entries`` erfüllt es ohne zu erben.
"""

from typing import Protocol

from .config_entry import ConfigEntry


class ConfigEntries(Protocol):
    """Was wir von HAs ``ConfigEntries`` brauchen (Class Scheme.md, 2.1, 3.2)."""

    # methods
    # region
    def async_get_entry(self, entry_id: str) -> ConfigEntry | None:
        """Integrationseintrag oder ``None``."""
    # endregion
