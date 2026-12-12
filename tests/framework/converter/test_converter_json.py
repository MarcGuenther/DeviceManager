"""Tests für die Converter hin und zurück (Class Scheme.md, 3.7)."""

from datetime import UTC, datetime

import pytest

from custom_components.device_manager.framework.converter import (CONVERTER_JSON_DATETIME,
                                                                  CONVERTER_JSON_FROZENSET,
                                                                  CONVERTER_JSON_STR)


@pytest.mark.parametrize("value", ["text", "", None])
def test_str_round_trip(value: str | None) -> None:
    assert CONVERTER_JSON_STR.from_json(CONVERTER_JSON_STR.to_json(value)) == value


def test_str_rejects_wrong_type() -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_STR.from_json(5)


@pytest.mark.parametrize("value", [datetime(2026, 12, 10, 14, 0, 0),
                                   datetime(2026, 12, 10, 14, 0, 0, tzinfo=UTC),
                                   None])
def test_datetime_round_trip(value: datetime | None) -> None:
    assert CONVERTER_JSON_DATETIME.from_json(CONVERTER_JSON_DATETIME.to_json(value)) == value


def test_datetime_is_iso_string() -> None:
    assert CONVERTER_JSON_DATETIME.to_json(datetime(2026, 12, 10, 14, 0, 0)) == "2026-12-10T14:00:00"


def test_datetime_rejects_wrong_type() -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_DATETIME.from_json(["2026"])


@pytest.mark.parametrize("value", [frozenset({"b", "a", "c"}), frozenset()])
def test_frozenset_round_trip(value: frozenset[str]) -> None:
    assert CONVERTER_JSON_FROZENSET.from_json(CONVERTER_JSON_FROZENSET.to_json(value)) == value


def test_frozenset_is_sorted_list() -> None:
    assert CONVERTER_JSON_FROZENSET.to_json(frozenset({"b", "a"})) == ["a", "b"]


@pytest.mark.parametrize("data", ["a", ["a", 1], None])
def test_frozenset_rejects_wrong_type(data: list[str | int] | str | None) -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_FROZENSET.from_json(data)  # type: ignore[arg-type]
