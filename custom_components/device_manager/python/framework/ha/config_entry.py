"""Was wir von HAs ``ConfigEntry`` lesen (Class Scheme.md, 2.1, 3.2).
Strukturelles Interface (C#: ``interface IConfigEntry``), nur lesend.
Ein Integrationseintrag in HA; HAs ``config_entries.ConfigEntry`` erfüllt es.
"""

from typing import Protocol


class ConfigEntry(Protocol):
    """Was wir von HAs ``ConfigEntry`` lesen (Class Scheme.md, 2.1, 3.2)."""

    # getter
    # region
    @property
    def domain(self) -> str:
        """Name der Integration, z. B. ``hue``."""
    # endregion
