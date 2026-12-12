"""Abschnitte unserer Datei (Class Scheme.md, 3.9)."""

from enum import Enum


class EnumSourceFileSection(Enum):
    """Ein Abschnitt je SaveLoadAdapter; der Wert ist der Schlüssel in der Datei."""

    DEVICES = "devices"
    ENTITIES = "entities"
    CATEGORIES = "categories"
    PERSONS = "persons"
    SUB_AREAS = "sub_areas"
    MANAGED_LABELS = "managed_labels"
    SETTINGS = "settings"
    DEVICE_TOOLS = "device_tools"
