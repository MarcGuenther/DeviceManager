"""Eine Quelle lehnt ab.
Codes z. B. ``ha_rejected``, ``data_invalid``.
Den Original-Fehler mit ``raise … from err`` anhängen.
"""

from .error import Error


class ErrorSource(Error):
    """Eine Quelle lehnt ab."""
