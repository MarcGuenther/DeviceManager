"""Zusammenhang zwischen Items stimmt nicht (Class Scheme.md, 1.10)."""

from .error import Error


class ErrorRelation(Error):
    """Geworfen vom Service, z. B. ``invalid_parent``, ``target_merged``."""
