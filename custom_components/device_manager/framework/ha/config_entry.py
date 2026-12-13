"""Was wir von HAs ``ConfigEntry`` lesen (Class Scheme.md, 2.1, 3.2)."""

from typing import Protocol


class ConfigEntry(Protocol):
    """Strukturelles Interface (C#: ``interface IConfigEntry``), nur lesend.

    Ein Integrationseintrag in HA; HAs ``config_entries.ConfigEntry`` erfüllt es.
    """

    @property
    def domain(self) -> str:
        """Name der Integration, z. B. ``hue``."""
