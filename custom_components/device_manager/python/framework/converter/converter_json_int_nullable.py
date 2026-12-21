"""Converter für ``int | None`` (Class Scheme.md, 3.7).
``int | None`` als Zahl oder ``null`` (C#: ``int?``); Kommazahlen und Wahrheitswerte sind ungültig.
"""

from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonIntNullable(ConverterJson[int | None]):
    """Converter für ``int | None`` (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: int | None) -> JsonValueType:
        return value

    @override
    def from_json(self, data: JsonValueType) -> int | None:
        if data is None or (isinstance(data, int) and not isinstance(data, bool)): return data
        raise TypeError(f"Ganzzahl oder null erwartet, nicht {type(data).__name__}")
    # endregion


CONVERTER_JSON_INT_NULLABLE: Final = ConverterJsonIntNullable()
