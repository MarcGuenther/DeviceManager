"""Regel eines Items verletzt (Class Scheme.md, 1.10).
Codes z. B. ``not_own``, ``cannot_enable``, ``merged``.
C#: ``InvalidOperationException``.
"""

from .error import Error


class ErrorRule(Error):
    """Regel eines Items verletzt (Class Scheme.md, 1.10)."""
