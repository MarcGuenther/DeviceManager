"""Converter für ``str | None`` (Class Scheme.md, 3.7)."""

from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonStrNullable(ConverterJson[str | None]):
    """``str | None`` als String oder ``null`` (C#: ``string?``) (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: str | None) -> JsonValueType:
        return value

    @override
    def from_json(self, data: JsonValueType) -> str | None:
        if data is None or isinstance(data, str): return data
        raise TypeError(f"String oder null erwartet, nicht {type(data).__name__}")
    # endregion


CONVERTER_JSON_STR_NULLABLE: Final = ConverterJsonStrNullable()
