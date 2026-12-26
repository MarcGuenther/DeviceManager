"""Tests für name_rank."""

import sys

import pytest

from custom_components.device_manager.python.framework.naming import name_rank


@pytest.mark.parametrize(("name", "base_name", "result"), [("Dach", "Dach", 1),
                                                           ("dach", "Dach", 1),
                                                           ("Dach 2", "Dach", 2),
                                                           ("Dach 10", "Dach", 10),
                                                           ("Dach 2", "Dach 2", 1),
                                                           ("Dach 1", "Dach", sys.maxsize),
                                                           ("Dach 02", "Dach", sys.maxsize),
                                                           ("Dach links", "Dach", sys.maxsize),
                                                           ("Keller", "Dach", sys.maxsize),
                                                           (None, "Dach", sys.maxsize)])
def test_name_rank(name: str | None,
                   base_name: str,
                   result: int) -> None:
    assert name_rank(name, base_name) == result
