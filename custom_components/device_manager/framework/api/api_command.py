"""Decorator ``command`` für Api-Methoden (Class Scheme.md, 3.10).
HA verlangt die Anmeldung der Befehle beim Laden (``async_setup``), die
Api-Objekte entstehen erst beim Einrichten. Der Decorator merkt sich deshalb
nur Name und Schema an der Methode (C#: Route-Attribut); ``api_commands()``
liefert sie später für die Anmeldung.
Schema: Schlüssel → Typ, z. B. ``{"category_id": str, Optional("name"): str,
Optional("icon"): str | None}``. Ein einfacher Schlüssel ist Pflicht, ein mit
``Optional`` markierter darf fehlen; ``| None`` erlaubt ``null``. Bei der
Anmeldung in HA wird daraus ``vol.Required``/``vol.Optional``.
"""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Final

_ATTRIBUTE: Final = "_api_command"


@dataclass(frozen=True)
class Optional:
    """Schlüssel, der in der Nachricht fehlen darf (C#: optionaler Parameter) (Class Scheme.md, 3.10)."""

    # member
    # region
    key: str
    # endregion


type Schema = dict[str | Optional, Any]


def command[F: Callable[..., Any]](name: str, schema: Schema) -> Callable[[F], F]:
    """Methode als WebSocket-Befehl ``name`` mit Schema ``schema`` markieren."""
    def mark(method: F) -> F:
        setattr(method, _ATTRIBUTE, (name, schema))
        return method
    return mark


def api_commands(api_class: type) -> list[tuple[str, Schema, str]]:
    """Alle markierten Methoden einer Api-Klasse: (Befehl, Schema, Methodenname)."""
    found: list[tuple[str, Schema, str]] = []
    for method_name in dir(api_class):
        marked = getattr(getattr(api_class, method_name), _ATTRIBUTE, None)
        if marked is not None:
            name, schema = marked
            found.append((name, schema, method_name))
    return found
