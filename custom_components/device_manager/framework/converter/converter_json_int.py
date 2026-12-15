"""Converter für ``int`` (Class Scheme.md, 3.7).
``int`` als Zahl; ``null``, Kommazahlen und Wahrheitswerte sind ungültig.
``bool`` erbt in Python von ``int`` (``isinstance(True, int)`` ist ``True``),
deshalb wird es ausdrücklich abgelehnt.
"""

from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonInt(ConverterJson[int]):
    """Converter für ``int`` (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: int) -> JsonValueType:
        return value

    @override
    def from_json(self, data: JsonValueType) -> int:
        if isinstance(data, int) and not isinstance(data, bool): return data
        raise TypeError(f"Ganzzahl erwartet, nicht {type(data).__name__}")
    # endregion


CONVERTER_JSON_INT: Final = ConverterJsonInt()
