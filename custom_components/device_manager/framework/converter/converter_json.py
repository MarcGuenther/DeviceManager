"""Umwandlung eines Werts in JSON und zurück (Class Scheme.md, 3.7).
Beide Richtungen an einer Stelle (C#: ``JsonConverter<T>``).
Converter haben keinen Zustand; je Klasse gibt es eine Konstante im
Modul (1.13, Regel 2).
"""

from abc import ABC, abstractmethod

from .json_value_type import JsonValueType


class ConverterJson[T](ABC):
    """Umwandlung eines Werts in JSON und zurück (Class Scheme.md, 3.7)."""

    # methods
    # region
    @abstractmethod
    def to_json(self, value: T) -> JsonValueType:
        """Wert für unsere Datei."""

    @abstractmethod
    def from_json(self, data: JsonValueType) -> T:
        """Wert aus unserer Datei; ``TypeError`` bei falschem JSON-Typ."""
    # endregion
