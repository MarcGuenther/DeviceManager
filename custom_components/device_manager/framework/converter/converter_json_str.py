"""Converter für ``str`` (Class Scheme.md, 3.7)."""

from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonStr(ConverterJson[str]):
    """``str`` als String; ``null`` ist ungültig (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: str) -> JsonValueType:
        return value

    @override
    def from_json(self, data: JsonValueType) -> str:
        if isinstance(data, str): return data
        raise TypeError(f"String erwartet, nicht {type(data).__name__}")
    # endregion


CONVERTER_JSON_STR: Final = ConverterJsonStr()
