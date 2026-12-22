"""Ein Member eines Items mit Startwert und aktuellem Wert.
Grundlage der Änderungsverfolgung (C#: ``Member<T>``).
Werte müssen unveränderlich sein (``frozenset``, ``tuple``, ``Info``),
sonst stimmt der Vergleich mit ``start`` nicht.
``start`` gilt nur für diesen Durchlauf; den dauerhaft gemerkten Wert der
Integration hält bei überschriebenen Infos die ``Info`` selbst.
"""

from typing import Final

from ..converter.converter_json import ConverterJson
from ..converter.json_value_type import JsonValueType


class Member[T]:
    """Ein Member eines Items mit Startwert und aktuellem Wert."""

    # getter
    # region
    @property
    def changed(self) -> bool:
        """``value`` weicht von ``start`` ab; nur dann wird geschrieben."""
        return self.value != self.start

    @property
    def json(self) -> JsonValueType:
        """``value`` als JSON-Wert; ohne Converter ein Programmfehler."""
        if self._converter is None:
            raise RuntimeError("Member ohne Converter hat keinen JSON-Wert")
        return self._converter.to_json(self.value)
    # endregion

    # new
    # region
    def __init__(self, *, start: T, converter: ConverterJson[T] | None) -> None:
        """``start`` ist Startwert und aktueller Wert; ``converter`` nur für Member, die in unsere Datei gehen."""
        self.start: T = start
        self.value: T = start
        self._converter: Final[ConverterJson[T] | None] = converter
    # endregion

    # methods
    # region
    def set(self, value: T) -> None:
        """Setzt ``value``; ``start`` bleibt."""
        self.value = value

    def accept(self) -> None:
        """Nach erfolgreichem Speichern: ``value`` wird neuer Startwert."""
        self.start = self.value
    # endregion
