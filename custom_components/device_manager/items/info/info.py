"""Eine Information eines Items mit angezeigtem Wert (Class Scheme.md, 3.5).
Unveränderlich (C#: ``record``); eine Änderung liefert ein neues Objekt.
Gleich sind zwei Infos nur bei gleicher Klasse und gleichen Werten, so
erkennt ``Member.changed`` auch einen Wechsel der Klasse.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Info(ABC):
    """Eine Information eines Items mit angezeigtem Wert (Class Scheme.md, 3.5)."""

    # member
    # region
    value: str | None
    # endregion

    # getter
    # region
    @property
    @abstractmethod
    def can_reset(self) -> bool:
        """Gibt es ein Original, zu dem man zurück kann? (C#: ``CanExecute``)."""
    # endregion

    # methods
    # region
    @abstractmethod
    def set_value(self, value: str | None) -> "Info":
        """Neues Objekt mit geändertem Wert."""

    @abstractmethod
    def reset(self) -> "Info":
        """Neues Objekt ohne eigene Änderung."""
    # endregion
