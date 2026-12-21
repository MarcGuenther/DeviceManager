"""Converter für ``datetime | None`` (Class Scheme.md, 3.7)."""

from datetime import datetime
from typing import Final, override

from .converter_json import ConverterJson
from .json_value_type import JsonValueType


class ConverterJsonDatetimeNullable(ConverterJson[datetime | None]):
    """``datetime | None`` als ISO-String oder ``null`` (C#: ``DateTime?``) (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: datetime | None) -> JsonValueType:
        if value is None: return None
        return value.isoformat()

    @override
    def from_json(self, data: JsonValueType) -> datetime | None:
        if data is None: return None
        if isinstance(data, str): return datetime.fromisoformat(data)
        raise TypeError(f"ISO-String oder null erwartet, nicht {type(data).__name__}")
    # endregion


CONVERTER_JSON_DATETIME_NULLABLE: Final = ConverterJsonDatetimeNullable()
