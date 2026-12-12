"""Item gibt es nicht (Class Scheme.md, 1.10)."""

from .error import Error


class ErrorNotFound(Error):
    """Geworfen von Service und SaveLoadAdapter, z. B. Code ``not_found``."""
