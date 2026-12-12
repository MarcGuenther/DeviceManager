"""Tests für die Converter hin und zurück (Class Scheme.md, 3.7)."""

from datetime import UTC, datetime

import pytest

from custom_components.device_manager.framework.converter import (CONVERTER_JSON_BOOL_NULLABLE,
                                                                  CONVERTER_JSON_DATETIME_NULLABLE,
                                                                  CONVERTER_JSON_FROZENSET,
                                                                  CONVERTER_JSON_INT,
                                                                  CONVERTER_JSON_STR,
                                                                  CONVERTER_JSON_STR_NULLABLE,
                                                                  JsonValueType)


@pytest.mark.parametrize("value", ["text", ""])
def test_str_round_trip(value: str) -> None:
    assert CONVERTER_JSON_STR.from_json(CONVERTER_JSON_STR.to_json(value)) == value


@pytest.mark.parametrize("data", [None, 5])
def test_str_rejects_wrong_type(data: JsonValueType) -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_STR.from_json(data)


@pytest.mark.parametrize("value", ["text", "", None])
def test_str_nullable_round_trip(value: str | None) -> None:
    assert CONVERTER_JSON_STR_NULLABLE.from_json(CONVERTER_JSON_STR_NULLABLE.to_json(value)) == value


def test_str_nullable_rejects_wrong_type() -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_STR_NULLABLE.from_json(5)


@pytest.mark.parametrize("value", [0, 3, -1])
def test_int_round_trip(value: int) -> None:
    assert CONVERTER_JSON_INT.from_json(CONVERTER_JSON_INT.to_json(value)) == value


@pytest.mark.parametrize("data", [None, True, 1.5, "1"])
def test_int_rejects_wrong_type(data: JsonValueType) -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_INT.from_json(data)


@pytest.mark.parametrize("value", [True, False, None])
def test_bool_nullable_round_trip(value: bool | None) -> None:
    assert CONVERTER_JSON_BOOL_NULLABLE.from_json(CONVERTER_JSON_BOOL_NULLABLE.to_json(value)) is value


@pytest.mark.parametrize("data", [0, 1, "true"])
def test_bool_nullable_rejects_wrong_type(data: JsonValueType) -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_BOOL_NULLABLE.from_json(data)


@pytest.mark.parametrize("value", [datetime(2026, 12, 10, 14, 0, 0),
                                   datetime(2026, 12, 10, 14, 0, 0, tzinfo=UTC),
                                   None])
def test_datetime_nullable_round_trip(value: datetime | None) -> None:
    assert CONVERTER_JSON_DATETIME_NULLABLE.from_json(CONVERTER_JSON_DATETIME_NULLABLE.to_json(value)) == value


def test_datetime_nullable_is_iso_string() -> None:
    assert CONVERTER_JSON_DATETIME_NULLABLE.to_json(datetime(2026, 12, 10, 14, 0, 0)) == "2026-12-10T14:00:00"


def test_datetime_nullable_rejects_wrong_type() -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_DATETIME_NULLABLE.from_json(["2026"])


@pytest.mark.parametrize("value", [frozenset({"b", "a", "c"}), frozenset()])
def test_frozenset_round_trip(value: frozenset[str]) -> None:
    assert CONVERTER_JSON_FROZENSET.from_json(CONVERTER_JSON_FROZENSET.to_json(value)) == value


def test_frozenset_is_sorted_list() -> None:
    assert CONVERTER_JSON_FROZENSET.to_json(frozenset({"b", "a"})) == ["a", "b"]


@pytest.mark.parametrize("data", ["a", ["a", 1], None])
def test_frozenset_rejects_wrong_type(data: list[str | int] | str | None) -> None:
    with pytest.raises(TypeError):
        CONVERTER_JSON_FROZENSET.from_json(data)  # type: ignore[arg-type]
