"""Tests für checked_name."""

import pytest

from custom_components.device_manager.python.framework.error import ErrorRule
from custom_components.device_manager.python.framework.naming import NAME_MAX_LENGTH, checked_name


def test_checked_name_strips() -> None:
    assert checked_name("  Dach  ") == "Dach"


def test_checked_name_allows_max_length() -> None:
    assert checked_name("x" * NAME_MAX_LENGTH) == "x" * NAME_MAX_LENGTH


@pytest.mark.parametrize(("name", "code"), [("", "name_empty"),
                                            ("  ", "name_empty"),
                                            ("x" * (NAME_MAX_LENGTH + 1), "name_too_long")])
def test_checked_name_rules(name: str,
                            code: str) -> None:
    with pytest.raises(ErrorRule) as info:
        checked_name(name)
    assert info.value.code == code
