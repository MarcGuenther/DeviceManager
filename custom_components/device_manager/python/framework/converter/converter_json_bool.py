"""Converter für ``bool`` (Class Scheme.md, 3.7)."""

from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonBool(ConverterJson[bool]):
    """``bool`` als ``true``/``false``; ``null`` und Zahlen sind ungültig (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: bool) -> JsonValueType:
        return value

    @override
    def from_json(self, data: JsonValueType) -> bool:
        if isinstance(data, bool): return data
        raise TypeError(f"Wahrheitswert erwartet, nicht {type(data).__name__}")
    # endregion


CONVERTER_JSON_BOOL: Final = ConverterJsonBool()
