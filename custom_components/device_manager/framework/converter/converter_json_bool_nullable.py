"""Converter für ``bool | None`` (Class Scheme.md, 3.7)."""

from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonBoolNullable(ConverterJson[bool | None]):
    """``bool | None`` als ``true``/``false`` oder ``null`` (C#: ``bool?``) (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: bool | None) -> JsonValueType:
        return value

    @override
    def from_json(self, data: JsonValueType) -> bool | None:
        if data is None or isinstance(data, bool): return data
        raise TypeError(f"Wahrheitswert oder null erwartet, nicht {type(data).__name__}")
    # endregion


CONVERTER_JSON_BOOL_NULLABLE: Final = ConverterJsonBoolNullable()
