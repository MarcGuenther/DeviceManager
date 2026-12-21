"""Tests für unique_name."""

import pytest

from custom_components.device_manager.python.framework.naming import unique_name


@pytest.mark.parametrize(("name", "taken", "result"), [("Dach", [], "Dach"),
                                                       ("Dach", ["Keller"], "Dach"),
                                                       ("Dach", ["dach"], "Dach (2)"),
                                                       ("Dach", ["Dach", "Dach (2)"], "Dach (3)"),
                                                       ("Dach", ["Dach (2)"], "Dach")])
def test_unique_name(name: str,
                     taken: list[str],
                     result: str) -> None:
    assert unique_name(name, taken) == result
