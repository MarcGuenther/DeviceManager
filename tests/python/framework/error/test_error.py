"""Tests für die Fehlerklassen (Class Scheme.md, 1.10)."""

import pytest

from custom_components.device_manager.python.framework.error import (Error,
                                                                     ErrorNotFound,
                                                                     ErrorRelation,
                                                                     ErrorRule,
                                                                     ErrorSource)


@pytest.mark.parametrize("error_class", [ErrorNotFound, ErrorRule, ErrorRelation, ErrorSource])
def test_error_carries_code_and_message(error_class: type[Error]) -> None:
    error = error_class(code="some_code",
                        message="Some text")
    assert error.code == "some_code"
    assert error.message == "Some text"
    assert str(error) == "Some text"


@pytest.mark.parametrize("error_class", [ErrorNotFound, ErrorRule, ErrorRelation, ErrorSource])
def test_entry_points_catch_every_error_as_error(error_class: type[Error]) -> None:
    with pytest.raises(Error):
        raise error_class(code="c",
                          message="m")


def test_error_kinds_are_distinct() -> None:
    with pytest.raises(ErrorRule):
        try:
            raise ErrorRule(code="not_own",
                            message="m")
        except ErrorNotFound:
            pytest.fail("ErrorRule darf nicht als ErrorNotFound gefangen werden")


def test_source_error_keeps_original_cause() -> None:
    original = ValueError("HA sagt nein")
    with pytest.raises(ErrorSource) as caught:
        try:
            raise original
        except ValueError as err:
            raise ErrorSource(code="ha_rejected",
                              message="Abgelehnt") from err
    assert caught.value.__cause__ is original
