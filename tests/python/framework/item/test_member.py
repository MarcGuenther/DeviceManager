"""Tests für Member (Class Scheme.md, 3.6)."""

import pytest

from custom_components.device_manager.python.framework.converter import CONVERTER_JSON_FROZENSET
from custom_components.device_manager.python.framework.item import Member


def test_new_member_is_unchanged() -> None:
    member = Member(start="a",
                    converter=None)
    assert member.value == "a"
    assert not member.changed


def test_set_changes_value_but_not_start() -> None:
    member = Member(start="a",
                    converter=None)
    member.set("b")
    assert member.value == "b"
    assert member.start == "a"
    assert member.changed


def test_set_back_to_start_is_unchanged() -> None:
    member = Member(start="a",
                    converter=None)
    member.set("b")
    member.set("a")
    assert not member.changed


def test_accept_makes_value_the_new_start() -> None:
    member = Member(start="a",
                    converter=None)
    member.set("b")
    member.accept()
    assert member.start == "b"
    assert not member.changed


def test_json_uses_converter() -> None:
    member = Member(start=frozenset({"b", "a"}),
                    converter=CONVERTER_JSON_FROZENSET)
    assert member.json == ["a", "b"]


def test_json_without_converter_is_programming_error() -> None:
    member = Member(start="a",
                    converter=None)
    with pytest.raises(RuntimeError):
        _ = member.json
