"""Converter für ein ``StrEnum`` (Class Scheme.md, 3.7).
Ein ``StrEnum`` als sein String-Wert (C#: ``JsonStringEnumConverter<TEnum>``).
Der Enum-Typ ist feste Einstellung, kein Zustand: je Enum eine Konstante
im Modul des Enums, z. B. ``CONVERTER_JSON_ENUM_SUBAREA_MODE``.
"""

from enum import StrEnum
from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonEnum[E: StrEnum](ConverterJson[E]):
    """Converter für ein ``StrEnum`` (Class Scheme.md, 3.7)."""

    # new
    # region
    def __init__(self, enum_type: type[E]) -> None:
        """``enum_type`` ist das ``StrEnum``, dessen Werte gelten."""
        self._enum_type: Final[type[E]] = enum_type
    # endregion

    # methods
    # region
    @override
    def to_json(self, value: E) -> JsonValueType:
        return value.value

    @override
    def from_json(self, data: JsonValueType) -> E:
        if isinstance(data, str):
            try:
                return self._enum_type(data)
            except ValueError as err:
                raise TypeError(f"Unbekannter Wert {data!r} für {self._enum_type.__name__}") from err
        raise TypeError(f"String erwartet, nicht {type(data).__name__}")
    # endregion
