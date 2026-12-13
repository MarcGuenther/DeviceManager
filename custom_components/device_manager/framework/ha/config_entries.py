"""Was wir von HAs ``ConfigEntries`` brauchen (Class Scheme.md, 2.1, 3.2)."""

from typing import Protocol

from .config_entry import ConfigEntry


class ConfigEntries(Protocol):
    """Strukturelles Interface (C#: ``interface IConfigEntries``).

    HAs ``hass.config_entries`` erfüllt es ohne zu erben.
    """

    def async_get_entry(self, entry_id: str) -> ConfigEntry | None:
        """Integrationseintrag oder ``None``."""
