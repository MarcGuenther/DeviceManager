"""Namen prüfen und vergeben (allgemeine Bausteine)."""

from .checked_name import NAME_MAX_LENGTH, checked_name
from .unique_name import unique_name

__all__ = ["NAME_MAX_LENGTH", "checked_name", "unique_name"]
