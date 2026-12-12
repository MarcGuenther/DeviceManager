"""Gemeinsame Einstellungen aller Tests.

Testebenen 1 und 2 (Class Scheme.md, 1.14) laufen ohne Home Assistant.
Das ``__init__.py`` der Integration importiert aber Home Assistant. Damit
``framework`` und ``items`` trotzdem ladbar sind, wird das Paket
``custom_components.device_manager`` hier als leeres Paket mit dem echten
Ordner eingetragen; sein ``__init__.py`` läuft dabei nicht.
"""

import sys
import types
from pathlib import Path

_PACKAGE_NAME = "custom_components.device_manager"
_PACKAGE_PATH = Path(__file__).resolve().parent.parent / "custom_components" / "device_manager"

if _PACKAGE_NAME not in sys.modules:
    _package = types.ModuleType(_PACKAGE_NAME)
    _package.__path__ = [str(_PACKAGE_PATH)]
    sys.modules[_PACKAGE_NAME] = _package
