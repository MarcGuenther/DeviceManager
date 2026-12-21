"""Converter für ``frozenset[str]`` (Class Scheme.md, 3.7)."""

from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonFrozenset(ConverterJson[frozenset[str]]):
    """``frozenset[str]`` als sortierte Liste (gleiche Menge, gleiche Datei) (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: frozenset[str]) -> JsonValueType:
        result: list[JsonValueType] = list(sorted(value))
        return result

    @override
    def from_json(self, data: JsonValueType) -> frozenset[str]:
        if not isinstance(data, list):
            raise TypeError(f"Liste erwartet, nicht {type(data).__name__}")
        result: set[str] = set()
        for entry in data:
            if not isinstance(entry, str):
                raise TypeError(f"Liste von Strings erwartet, Eintrag ist {type(entry).__name__}")
            result.add(entry)
        return frozenset(result)
    # endregion


CONVERTER_JSON_FROZENSET: Final = ConverterJsonFrozenset()
