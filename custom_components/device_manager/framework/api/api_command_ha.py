"""Anmeldung der ``@command``-Methoden als WebSocket-Befehle bei HA (Class Scheme.md, 3.10).

Nur mit HA prüfbar (Testebene 3); deshalb nicht im Paket exportiert.
"""

from collections.abc import Callable, Iterable
from types import NoneType, UnionType
from typing import Any, get_args

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant

from .api import Api
from .api_command import Optional, Schema, api_commands
from .connection import Msg


def register_commands(hass: HomeAssistant,
                      domain: str,
                      kinds: Iterable[type[Api]],
                      find_api: Callable[[type[Api]], Api | None]) -> None:
    """Jede markierte Methode als Befehl ``<domain>/<name>`` anmelden (einmal in ``async_setup``).

    ``find_api`` liefert zur Laufzeit das laufende Objekt; ``None`` heißt, die
    Integration ist nicht eingerichtet → Antwort ``not_ready``.
    """
    for kind in kinds:
        for name, schema, method_name in api_commands(kind):
            websocket_api.async_register_command(hass,
                                                 _handler(f"{domain}/{name}",
                                                          schema,
                                                          kind,
                                                          method_name,
                                                          find_api))


def _handler(command_type: str,
             schema: Schema,
             kind: type[Api],
             method_name: str,
             find_api: Callable[[type[Api]], Api | None]) -> Any:
    """Befehl nur für Administratoren, async; ruft die Methode des laufenden Api-Objekts auf."""
    async def run(_hass: HomeAssistant,
                  connection: websocket_api.ActiveConnection,
                  msg: Msg) -> None:
        api = find_api(kind)
        if api is None:
            connection.send_error(msg["id"],
                                  "not_ready",
                                  "Device Manager ist nicht eingerichtet.")
            return
        await getattr(api, method_name)(connection,
                                        msg)

    full_schema = {vol.Required("type"): command_type, **_vol_schema(schema)}
    return websocket_api.websocket_command(full_schema)(websocket_api.require_admin(websocket_api.async_response(run)))


def _vol_schema(schema: Schema) -> dict[Any, Any]:
    """Einfacher Schlüssel → ``vol.Required``, ``Optional`` → ``vol.Optional``; ``X | None`` → ``vol.Any``."""
    result: dict[Any, Any] = {}
    for key, kind in schema.items():
        marker = vol.Optional(key.key) if isinstance(key, Optional) else vol.Required(key)
        result[marker] = _validator(kind)
    return result


def _validator(kind: Any) -> Any:
    """Typ als Prüfung; bei ``str | None`` darf auch ``null`` kommen."""
    if isinstance(kind, UnionType):
        return vol.Any(*(None if part is NoneType else part for part in get_args(kind)))
    return kind
