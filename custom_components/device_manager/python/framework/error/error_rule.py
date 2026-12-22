"""Eine Regel ist verletzt.
Codes z. B. ``not_own``, ``enable_blocked``, ``duplicate_name``.
C#: ``InvalidOperationException``.
"""

from .error import Error


class ErrorRule(Error):
    """Eine Regel ist verletzt."""
