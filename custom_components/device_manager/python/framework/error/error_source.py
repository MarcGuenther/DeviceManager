"""Eine Quelle lehnt ab (Class Scheme.md, 1.10).
Codes z. B. ``ha_rejected``, ``save_failed``.
Den Original-Fehler mit ``raise … from err`` anhängen.
"""

from .error import Error


class ErrorSource(Error):
    """Eine Quelle lehnt ab (Class Scheme.md, 1.10)."""
