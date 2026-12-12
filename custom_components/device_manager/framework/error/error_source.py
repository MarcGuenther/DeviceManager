"""Eine Quelle lehnt ab (Class Scheme.md, 1.10)."""

from .error import Error


class ErrorSource(Error):
    """Geworfen vom SaveLoadAdapter und ``SourceFile.flush()``, z. B. ``ha_rejected``, ``save_failed``.

    Den Original-Fehler mit ``raise … from err`` anhängen.
    """
