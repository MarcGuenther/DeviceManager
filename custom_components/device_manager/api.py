"""WebSocket-Befehle, über die das Panel mit dem Backend spricht.

Jeder Befehl ist eine Funktion mit Dekoratoren (C#: ungefähr wie Attribute an
einer Controller-Action):
- websocket_command: Name des Befehls ("type") und Schema der Parameter
- require_admin:     nur für Administratoren
- async_response:    die Funktion ist async (darf also awaiten, z. B. Speichern)

Das Panel ruft sie mit hass.callWS({type: "device_manager/...", ...}) auf.
"""

from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN, MAX_NAME_LENGTH
from .store import UNCHANGED, DeviceManagerStore, StoreError

# Name: Text, 1–50 Zeichen. Icon: leer (= Standard) oder "prefix:name", z. B. mdi:lightbulb
NAME_SCHEMA = vol.All(cv.string, vol.Length(min=1, max=MAX_NAME_LENGTH))
ICON_SCHEMA = vol.Any(None, "", cv.icon)
# Übergeordnete Kategorie: null (= Hauptkategorie) oder eine Kategorie-ID
PARENT_SCHEMA = vol.Any(None, cv.string)


@callback
def async_register_api(hass: HomeAssistant) -> None:
    """Alle Befehle bei Home Assistant anmelden (einmal in async_setup)."""
    for command in (
        ws_info,
        ws_data,
        ws_category_create,
        ws_category_update,
        ws_category_delete,
        ws_category_reorder,
        ws_category_move,
        ws_category_collapse,
        ws_device_assign,
    ):
        websocket_api.async_register_command(hass, command)


def _get_store(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> DeviceManagerStore | None:
    """Store holen. Ist die Integration nicht eingerichtet, Fehler ans Panel senden."""
    store = hass.data.get(DOMAIN, {}).get("store")
    if store is None:
        connection.send_error(
            msg["id"], "not_ready", "Device Manager ist nicht eingerichtet."
        )
    return store


# ---------------------------------------------------------------------- Info


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/info"})
@websocket_api.require_admin
@callback
def ws_info(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Grunddaten (Version, Anzahl Geräte/Entitäten)."""
    connection.send_result(
        msg["id"],
        {
            "version": hass.data.get(DOMAIN, {}).get("version"),
            "device_count": len(dr.async_get(hass).devices),
            "entity_count": len(er.async_get(hass).entities),
        },
    )


# ---------------------------------------------------------------------- Gesamtdaten


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/data"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Alles, was die Seitenleiste braucht: Kategorien + alle Geräte mit Zuordnung."""
    store = _get_store(hass, connection, msg)
    if store is None:
        return

    device_registry = dr.async_get(hass)
    all_devices = list(device_registry.devices.values())
    # Zuordnungen von gelöschten Geräten/Kategorien aufräumen.
    # Hinweis: Die IDs explizit aus den DeviceEntry-Objekten holen. set(devices)
    # liefert in neueren HA-Versionen nicht die Schlüssel (anders als bei dict).
    await store.async_cleanup({device.id for device in all_devices})

    devices = [
        {
            "id": device.id,
            # Wie HA selbst: vom Nutzer vergebener Name, sonst Name der Integration
            "name": device.name_by_user or device.name or "(ohne Namen)",
            "disabled": device.disabled_by is not None,
            "category_id": store.category_of(device.id),
            # Bereich und Labels kommen aus HA selbst (nur lesend angezeigt)
            "area_id": device.area_id,
            "labels": sorted(device.labels),
        }
        for device in all_devices
    ]

    # Bereiche und Labels von Home Assistant. Das Panel zeigt sie als
    # alternative Gruppierung an; geändert werden sie (noch) nicht.
    areas = [
        {"id": area.id, "name": area.name, "icon": area.icon}
        for area in ar.async_get(hass).async_list_areas()
    ]
    labels = [
        {
            "id": label.label_id,
            "name": label.name,
            "icon": label.icon,
            "color": label.color,
        }
        for label in lr.async_get(hass).async_list_labels()
    ]

    connection.send_result(
        msg["id"],
        {
            "version": hass.data[DOMAIN]["version"],
            "categories": store.categories,
            "unassigned_collapsed": store.unassigned_collapsed,
            "devices": devices,
            "areas": areas,
            "labels": labels,
        },
    )


# ---------------------------------------------------------------------- Kategorien


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/create",
        vol.Required("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("parent_id"): PARENT_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_category_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    if (store := _get_store(hass, connection, msg)) is None:
        return
    try:
        category = await store.async_create_category(
            msg["name"], msg.get("icon"), msg.get("parent_id")
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], category)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/update",
        vol.Required("category_id"): cv.string,
        vol.Optional("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        # Fehlt der Schlüssel, bleibt der Elternteil; null = Hauptkategorie
        vol.Optional("parent_id"): PARENT_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_category_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    if (store := _get_store(hass, connection, msg)) is None:
        return
    try:
        category = await store.async_update_category(
            msg["category_id"],
            name=msg.get("name"),
            icon=msg.get("icon"),
            parent_id=msg.get("parent_id", UNCHANGED),
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], category)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/delete",
        vol.Required("category_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_category_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    if (store := _get_store(hass, connection, msg)) is None:
        return
    try:
        await store.async_delete_category(msg["category_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/reorder",
        vol.Required("order"): [cv.string],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_category_reorder(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    if (store := _get_store(hass, connection, msg)) is None:
        return
    await store.async_reorder_categories(msg["order"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/move",
        vol.Required("category_id"): cv.string,
        vol.Required("parent_id"): PARENT_SCHEMA,  # null = Hauptkategorie
        # Position unter den neuen Geschwistern; fehlt/null = ans Ende
        vol.Optional("index"): vol.Any(None, vol.All(vol.Coerce(int), vol.Range(min=0))),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_category_move(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    if (store := _get_store(hass, connection, msg)) is None:
        return
    try:
        await store.async_move_category(
            msg["category_id"], msg["parent_id"], msg.get("index")
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/collapse",
        vol.Required("category_id"): cv.string,  # auch "unassigned"
        vol.Required("collapsed"): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_category_collapse(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    if (store := _get_store(hass, connection, msg)) is None:
        return
    try:
        await store.async_set_collapsed(msg["category_id"], msg["collapsed"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Geräte


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/assign",
        vol.Required("device_id"): cv.string,
        # None oder "unassigned" = nach „Nicht zugeordnet“
        vol.Required("category_id"): vol.Any(None, cv.string),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_assign(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    if (store := _get_store(hass, connection, msg)) is None:
        return
    if dr.async_get(hass).async_get(msg["device_id"]) is None:
        connection.send_error(msg["id"], "not_found", "Das Gerät wurde nicht gefunden.")
        return
    try:
        await store.async_assign_device(msg["device_id"], msg["category_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])
