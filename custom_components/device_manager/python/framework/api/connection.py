"""Was die Api von HAs ``ActiveConnection`` braucht (Class Scheme.md, 3.10).
Strukturelles Interface (C#: ``interface IConnection``).
HAs ``ActiveConnection`` erfüllt es, ohne zu erben; Tests übergeben eine Test-Verbindung.
"""

from typing import Any, Protocol

from ..converter import JsonValueType

type Msg = dict[str, Any]


class Connection(Protocol):
    """Was die Api von HAs ``ActiveConnection`` braucht (Class Scheme.md, 3.10)."""

    # methods
    # region
    def send_result(self, msg_id: int, result: JsonValueType) -> None:
        """Erfolg ans Panel."""

    def send_error(self, msg_id: int, code: str, message: str) -> None:
        """Fehler mit Code und Text ans Panel."""
    # endregion
