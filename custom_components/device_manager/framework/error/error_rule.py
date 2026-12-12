"""Regel eines Items verletzt (Class Scheme.md, 1.10)."""

from .error import Error


class ErrorRule(Error):
    """Geworfen vom Item selbst, z. B. ``not_own``, ``cannot_enable``, ``merged``.

    C#: ``InvalidOperationException``.
    """
