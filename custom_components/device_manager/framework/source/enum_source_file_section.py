"""Abschnitte unserer Datei (Class Scheme.md, 3.9).
Ein Abschnitt je SaveLoadAdapter; der Wert ist der Schlüssel in der Datei.
"""

from enum import Enum


class EnumSourceFileSection(Enum):
    """Abschnitte unserer Datei (Class Scheme.md, 3.9)."""

    # member
    # region
    DEVICES = "devices"
    ENTITIES = "entities"
    CATEGORIES = "categories"
    PERSONS = "persons"
    SUB_AREAS = "sub_areas"
    MANAGED_LABELS = "managed_labels"
    SETTINGS = "settings"
    DEVICE_TOOLS = "device_tools"
    # endregion
