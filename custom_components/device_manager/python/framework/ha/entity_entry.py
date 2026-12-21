"""Was wir von HAs ``RegistryEntry`` einer Entität lesen (Class Scheme.md, 2.3).
Strukturelles Interface (C#: ``interface IEntityEntry``), nur lesend.
HAs ``entity_registry.RegistryEntry`` erfüllt es; Properties statt Felder,
damit es kovariant bleibt. ``disabled_by``, ``hidden_by`` und
``entity_category`` sind in HA ``StrEnum``; ``disabled_by`` übersetzt der
SaveLoadAdapter in ``EnumRegistryEntryDisabler``.
"""

from collections.abc import Set
from typing import Protocol


class EntityEntry(Protocol):
    """Was wir von HAs ``RegistryEntry`` einer Entität lesen (Class Scheme.md, 2.3)."""

    # getter
    # region
    @property
    def id(self) -> str:
        """Feste Registry-ID der Entität."""

    @property
    def entity_id(self) -> str:
        """Sichtbare ID, z. B. ``sensor.wohnzimmer_temp``."""

    @property
    def name(self) -> str | None:
        """Vom Nutzer vergebener Name."""

    @property
    def original_name(self) -> str | None:
        """Name der Integration."""

    @property
    def icon(self) -> str | None:
        """Vom Nutzer vergebenes Icon."""

    @property
    def original_icon(self) -> str | None:
        """Icon der Integration."""

    @property
    def labels(self) -> Set[str]:
        """IDs der Labels."""

    @property
    def disabled_by(self) -> str | None:
        """Wer deaktiviert hat; ``None`` = aktiv."""

    @property
    def hidden_by(self) -> str | None:
        """Wer ausgeblendet hat; ``None`` = sichtbar."""

    @property
    def device_id(self) -> str | None:
        """Gerät, an dem die Entität in HA hängt."""

    @property
    def entity_category(self) -> str | None:
        """``None``, ``config`` oder ``diagnostic``."""
    # endregion
