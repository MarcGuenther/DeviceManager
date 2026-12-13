"""Protocols für die Teile von Home Assistant, die wir nutzen (Class Scheme.md, 2.7).

HA lässt sich unter Windows nicht installieren; HAs Klassen erfüllen diese
Protocols strukturell. Beim Veröffentlichen können sie durch HAs Typen
ersetzt werden (wie ``JsonValueType``).
"""

from .state import State
from .state_machine import StateMachine

__all__ = ["State",
           "StateMachine"]
