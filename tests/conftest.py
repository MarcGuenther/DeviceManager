"""Gemeinsame Einstellungen aller Tests.

Testebenen 1 und 2 (Class Scheme.md, 1.14) laufen ohne Home Assistant.
Das ``__init__.py`` der Integration importiert aber Home Assistant. Damit
``framework`` und ``items`` trotzdem ladbar sind, wird das Paket
``custom_components.device_manager`` hier als leeres Paket mit dem echten
Ordner eingetragen; sein ``__init__.py`` läuft dabei nicht.
"""

import sys
import types
from collections.abc import Callable
from pathlib import Path

import pytest

_PACKAGE_NAME = "custom_components.device_manager"
_PACKAGE_PATH = Path(__file__).resolve().parent.parent / "custom_components" / "device_manager"

if _PACKAGE_NAME not in sys.modules:
    _package = types.ModuleType(_PACKAGE_NAME)
    _package.__path__ = [str(_PACKAGE_PATH)]
    sys.modules[_PACKAGE_NAME] = _package

# Erst nach dem Eintragen des Pakets importierbar.
from custom_components.device_manager.python.framework.converter import JsonValueType  # noqa: E402
from custom_components.device_manager.python.framework.source import SourceFile  # noqa: E402


class StoreNone:
    """Test-Store ohne Platte und ohne Datei; erfüllt das Protocol ``Store`` strukturell."""

    async def async_load(self) -> dict[str, JsonValueType] | None:
        return None

    def async_delay_save(self,
                         data_func: Callable[[], dict[str, JsonValueType]],
                         delay: float) -> None:
        pass

    async def async_save(self, data: dict[str, JsonValueType]) -> None:
        pass


@pytest.fixture
def source_file() -> SourceFile:
    """Leeres ``SourceFile`` im Arbeitsspeicher für SaveLoadAdapter-Tests (C#: Fake über ``IStore``)."""
    return SourceFile(store=StoreNone())
