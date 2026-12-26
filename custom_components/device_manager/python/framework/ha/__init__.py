"""Protocols für die Teile von Home Assistant, die wir nutzen.

HA lässt sich unter Windows nicht installieren (E15); HAs Klassen erfüllen diese
Protocols strukturell. Beim Veröffentlichen können sie durch HAs Typen
ersetzt werden (wie ``JsonValueType``).
"""

from .area_entry import AreaEntry
from .area_registry import AreaRegistry
from .config_entries import ConfigEntries
from .config_entry import ConfigEntry
from .device_entry import DeviceEntry
from .device_registry import DeviceRegistry
from .entity_entry import EntityEntry
from .entity_registry import EntityRegistry
from .enum_device_entry_disabler import EnumDeviceEntryDisabler
from .enum_device_entry_type import EnumDeviceEntryType
from .enum_registry_entry_disabler import EnumRegistryEntryDisabler
from .event import Event
from .event_bus import EventBus
from .floor_entry import FloorEntry
from .floor_registry import FloorRegistry
from .label_entry import LabelEntry
from .label_registry import LabelRegistry
from .state import State
from .state_machine import StateMachine

__all__ = ["AreaEntry",
           "AreaRegistry",
           "ConfigEntries",
           "ConfigEntry",
           "DeviceEntry",
           "DeviceRegistry",
           "EntityEntry",
           "EntityRegistry",
           "EnumDeviceEntryDisabler",
           "EnumDeviceEntryType",
           "EnumRegistryEntryDisabler",
           "Event",
           "EventBus",
           "FloorEntry",
           "FloorRegistry",
           "LabelEntry",
           "LabelRegistry",
           "State",
           "StateMachine"]
