"""Was wir von HAs ``StateMachine`` (``hass.states``) brauchen (Class Scheme.md, 2.7).
Strukturelles Interface (C#: ``interface IStateMachine``).
``hass.states`` erfüllt es ohne zu erben und wird direkt übergeben;
Tests übergeben eine Test-StateMachine. ``Sequence`` statt ``list``, weil
``list`` invariant ist und HAs ``list[State]`` sonst nicht passt.
"""

from collections.abc import Sequence
from typing import Protocol

from .state import State


class StateMachine(Protocol):
    """Was wir von HAs ``StateMachine`` (``hass.states``) brauchen (Class Scheme.md, 2.7)."""

    # methods
    # region
    def async_all(self, domain_filter: str) -> Sequence[State]:
        """Alle Zustände einer Domäne, z. B. ``"person"``."""
    # endregion
