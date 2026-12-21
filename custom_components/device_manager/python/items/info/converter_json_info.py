"""Converter für ``Info`` (Class Scheme.md, 3.7).
``InfoOverridden`` als ``{"value": …, "original": …}``.
In unserer Datei stehen nur überschriebene Infos; ``InfoOwn`` und
``InfoIntegration`` erzeugt der SaveLoadAdapter aus dem Wert in HA
(Factory, 3.2). Eine andere Info hier ist ein Programmfehler.
"""

from typing import Final, override

from ...framework.converter import ConverterJson, JsonValueType
from .info import Info
from .info_overridden import InfoOverridden


class ConverterJsonInfo(ConverterJson[Info]):
    """Converter für ``Info`` (Class Scheme.md, 3.7)."""

    # methods
    # region
    @override
    def to_json(self, value: Info) -> JsonValueType:
        if not isinstance(value, InfoOverridden):
            raise TypeError(f"InfoOverridden erwartet, nicht {type(value).__name__}")
        return {"value": value.value, "original": value.original}

    @override
    def from_json(self, data: JsonValueType) -> Info:
        if not isinstance(data, dict):
            raise TypeError(f"Objekt erwartet, nicht {type(data).__name__}")
        return InfoOverridden(_str_nullable(data, "value"), original=_str_nullable(data, "original"))
    # endregion


def _str_nullable(data: dict[str, JsonValueType], key: str) -> str | None:
    if key not in data:
        raise TypeError(f"Schlüssel {key!r} fehlt")
    entry = data[key]
    if entry is None or isinstance(entry, str): return entry
    raise TypeError(f"{key!r}: String oder null erwartet, nicht {type(entry).__name__}")


CONVERTER_JSON_INFO: Final = ConverterJsonInfo()
