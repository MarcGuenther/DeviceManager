"""Protocols für die Teile von Home Assistant, die wir nutzen (Class Scheme.md, 2.6, 2.7, 3.11).

HA lässt sich unter Windows nicht installieren; HAs Klassen erfüllen diese
Protocols strukturell. Beim Veröffentlichen können sie durch HAs Typen
ersetzt werden (wie ``JsonValueType``).
"""

from .event import Event
from .event_bus import EventBus
from .floor_entry import FloorEntry
from .floor_registry import FloorRegistry
from .state import State
from .state_machine import StateMachine

__all__ = ["Event",
           "EventBus",
           "FloorEntry",
           "FloorRegistry",
           "State",
           "StateMachine"]
