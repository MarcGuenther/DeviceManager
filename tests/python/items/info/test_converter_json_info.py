"""Tests für ConverterJsonInfo (Class Scheme.md, 3.7)."""

import pytest

from custom_components.device_manager.python.framework.converter import JsonValueType
from custom_components.device_manager.python.items.info import (CONVERTER_JSON_INFO,
                                                                Info,
                                                                InfoIntegration,
                                                                InfoOverridden,
                                                                InfoOwn)


@pytest.mark.parametrize("info", [InfoOverridden("Signify", original="Philips"),
                                  InfoOverridden(None, original=None)])
def test_round_trip(info: InfoOverridden) -> None:
    assert CONVERTER_JSON_INFO.from_json(CONVERTER_JSON_INFO.to_json(info)) == info


def test_to_json_format() -> None:
    info = InfoOverridden("Signify",
                          original="Philips")
    assert CONVERTER_JSON_INFO.to_json(info) == {"value": "Signify", "original": "Philips"}


@pytest.mark.parametrize("info", [InfoOwn("x"), InfoIntegration("x")])
def test_to_json_rejects_other_info(info: Info) -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_INFO.to_json(info)


@pytest.mark.parametrize("data", ["Signify",
                                  None,
                                  {"value": "Signify"},
                                  {"original": "Philips"},
                                  {"value": 5, "original": "Philips"},
                                  {"value": "Signify", "original": True}])
def test_from_json_rejects_invalid(data: JsonValueType) -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_INFO.from_json(data)
