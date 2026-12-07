"""WebSocket-Befehle, über die das Panel mit dem Backend spricht.

Jeder Befehl ist eine Funktion mit Dekoratoren (C#: ungefähr wie Attribute an
einer Controller-Action):
- websocket_command: Name des Befehls ("type") und Schema der Parameter
- require_admin:     nur für Administratoren
- async_response:    die Funktion ist async (darf also awaiten, z. B. Speichern)
- _with_store:       gemeinsamer Rahmen – holt den Store und meldet Fehler
                     (StoreError) ans Panel, siehe unten

Das Panel ruft sie mit hass.callWS({type: "device_manager/...", ...}) auf.
"""

from __future__ import annotations

import functools
from collections.abc import Awaitable, Callable
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .const import DEVICE_INFO_ATTRS, DOMAIN, MAX_NAME_LENGTH, OFFER_VIEWS, UNASSIGNED_ID
from .device_tools_import import DT_DOMAIN, async_device_tools_inventory, build_import
from .ha_sync import HaSync
from .migration import (
    async_create_own_devices,
    async_remove_device_tools_entries,
    async_wizard_status,
    restart_pending,
)
from .overrides import OverrideEngine
from .panel_data import async_build_panel_data
from .store import SUBAREA_MODES, UNCHANGED, DeviceManagerStore, StoreError
from .util import create_own_device, get_persons, is_own_device

# ---------------------------------------------------------------------- Schemas der Parameter

# Name: Text, 1–50 Zeichen. Icon: leer (= Standard) oder "prefix:name", z. B. mdi:lightbulb
NAME_SCHEMA = vol.All(cv.string, vol.Length(min=1, max=MAX_NAME_LENGTH))
ICON_SCHEMA = vol.Any(None, "", cv.icon)
# Eine ID oder null (je nach Befehl: Hauptkategorie, kein Bereich, „Nicht zugeordnet“ …)
OPTIONAL_ID_SCHEMA = vol.Any(None, cv.string)
# Übergeordnete Kategorie: null (= Hauptkategorie) oder eine Kategorie-ID
PARENT_SCHEMA = OPTIONAL_ID_SCHEMA
# Ein oder mehrere Geräte/Entitäten (Mehrfachauswahl) – ein Speichervorgang
IDS_SCHEMA = vol.All([cv.string], vol.Length(min=1))
# „Geräte anbieten für …“: je Ansicht true/false/null (null = wie übergeordnet)
OFFER_SCHEMA = vol.Schema({vol.Optional(view): vol.Any(None, cv.boolean) for view in OFFER_VIEWS})
# Label-Farbe von HA-Labels und Personen: Name aus der HA-Farbpalette
# (z. B. "red", "light-blue") oder "#rrggbb"; "" = keine Farbe
COLOR_SCHEMA = vol.Any(None, "", vol.All(cv.string, vol.Match(r"^(#[0-9a-fA-F]{6}|[a-z-]+)$")))
# Standardfarbe (Kategorien, Unterbereiche, Einstellungen): ohne Formatprüfung
DEFAULT_COLOR_SCHEMA = vol.Any(None, "", cv.string)
# Label-Beschreibung: freier Text, "" = keine
DESCRIPTION_SCHEMA = vol.Any(None, vol.All(cv.string, vol.Length(max=500)))

SETTINGS_SCHEMA = vol.Schema(
    {
        vol.Optional("subarea_mode"): vol.In(SUBAREA_MODES),
        vol.Optional("subarea_color"): DEFAULT_COLOR_SCHEMA,
        vol.Optional("person_labels"): cv.boolean,
        vol.Optional("category_labels"): cv.boolean,
        vol.Optional("category_color"): DEFAULT_COLOR_SCHEMA,
        vol.Optional("show_counts"): cv.boolean,
    }
)


@callback
def async_register_api(hass: HomeAssistant) -> None:
    """Alle Befehle bei Home Assistant anmelden (einmal in async_setup)."""
    for command in (
        ws_data,
        ws_category_create,
        ws_category_update,
        ws_category_delete,
        ws_category_move,
        ws_category_collapse,
        ws_category_collapse_all,
        ws_device_assign,
        ws_device_create,
        ws_device_delete,
        ws_entity_move,
        ws_device_merge,
        ws_device_unmerge,
        ws_device_assign_person,
        ws_device_set_area,
        ws_area_create_sub,
        ws_area_update_sub,
        ws_area_delete_sub,
        ws_area_create,
        ws_area_update,
        ws_area_delete,
        ws_area_move,
        ws_device_set_labels,
        ws_entity_set_labels,
        ws_device_update_info,
        ws_device_set_description,
        ws_label_create,
        ws_label_update,
        ws_label_delete,
        ws_person_update,
        ws_settings_preview,
        ws_settings_save,
        ws_device_tools_inventory,
        ws_device_tools_import,
        ws_overrides_set_active,
        ws_overrides_overview,
        ws_import_dt_status,
        ws_import_dt_create_devices,
        ws_import_dt_remove,
    ):
        websocket_api.async_register_command(hass, command)


# ---------------------------------------------------------------------- Gemeinsamer Rahmen

StoreHandler = Callable[
    [HomeAssistant, websocket_api.ActiveConnection, dict[str, Any], DeviceManagerStore],
    Awaitable[None],
]


def _with_store(handler: StoreHandler) -> Callable[..., Awaitable[None]]:
    """Gemeinsamer Rahmen aller Befehle.

    - Store holen; ist die Integration nicht eingerichtet, „not_ready“ melden.
    - Der Befehl bekommt den Store als vierten Parameter.
    - Ein StoreError (aus Store, Abgleich, Mechanik oder den Prüfungen unten)
      wird als Fehlerantwort mit seinem Code und Text ans Panel gesendet.
    """

    @functools.wraps(handler)
    async def run(
        hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
    ) -> None:
        store = hass.data.get(DOMAIN, {}).get("store")
        if store is None:
            connection.send_error(msg["id"], "not_ready", "Device Manager ist nicht eingerichtet.")
            return
        try:
            await handler(hass, connection, msg, store)
        except StoreError as err:
            connection.send_error(msg["id"], err.code, str(err))

    return run


def _get_sync(hass: HomeAssistant) -> HaSync:
    """Abgleich mit HA (wird zusammen mit dem Store angelegt, siehe __init__.py)."""
    return hass.data[DOMAIN]["sync"]


def _get_engine(hass: HomeAssistant) -> OverrideEngine:
    """Überschreib-Mechanik (wird zusammen mit dem Store angelegt, siehe __init__.py)."""
    return hass.data[DOMAIN]["engine"]


def _is_chosen(value: str | None) -> bool:
    """Wurde etwas ausgewählt? (None und „Nicht zugeordnet“ heißen: nichts)"""
    return value not in (None, UNASSIGNED_ID)


def _require_devices(hass: HomeAssistant, device_ids: list[str]) -> None:
    """Fehler, wenn eines der Geräte nicht (mehr) existiert."""
    registry = dr.async_get(hass)
    if any(registry.async_get(device_id) is None for device_id in device_ids):
        raise StoreError("not_found", "Ein Gerät wurde nicht gefunden.")


def _require_person(hass: HomeAssistant, person_id: str | None) -> None:
    """Fehler, wenn eine Person gewählt ist, die es nicht gibt."""
    if _is_chosen(person_id) and person_id not in {p["id"] for p in get_persons(hass)}:
        raise StoreError("not_found", "Die Person wurde nicht gefunden.")


# ---------------------------------------------------------------------- Gesamtdaten


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/data"})
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_data(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Alles, was das Panel anzeigt (Aufbau siehe panel_data.py)."""
    connection.send_result(msg["id"], await async_build_panel_data(hass, store, _get_engine(hass)))

# ---------------------------------------------------------------------- Kategorien


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/create",
        vol.Required("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("parent_id"): PARENT_SCHEMA,
        vol.Optional("offer"): OFFER_SCHEMA,
        # Als Label in HA: true/false, null = wie übergeordnet
        vol.Optional("ha_label"): vol.Any(None, cv.boolean),
        vol.Optional("color"): DEFAULT_COLOR_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_category_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Kategorie anlegen."""
    category = await store.async_create_category(
        msg["name"],
        msg.get("icon"),
        msg.get("parent_id"),
        msg.get("offer"),
        msg.get("ha_label"),
        msg.get("color"),
    )
    await _get_sync(hass).async_sync_all()
    connection.send_result(msg["id"], category)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/update",
        vol.Required("category_id"): cv.string,
        vol.Optional("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        # Fehlt der Schlüssel, bleibt der Elternteil; null = Hauptkategorie
        vol.Optional("parent_id"): PARENT_SCHEMA,
        vol.Optional("offer"): OFFER_SCHEMA,
        vol.Optional("ha_label"): vol.Any(None, cv.boolean),
        vol.Optional("color"): DEFAULT_COLOR_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_category_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Kategorie ändern."""
    category = await store.async_update_category(
        msg["category_id"],
        name=msg.get("name"),
        icon=msg.get("icon"),
        parent_id=msg.get("parent_id", UNCHANGED),
        offer=msg.get("offer"),
        ha_label=msg.get("ha_label", UNCHANGED),
        color=msg.get("color", UNCHANGED),
    )
    await _get_sync(hass).async_sync_all()  # Kategorie-Labels nachziehen
    connection.send_result(msg["id"], category)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/delete",
        vol.Required("category_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_category_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Kategorie löschen."""
    await store.async_delete_category(msg["category_id"])
    await _get_sync(hass).async_sync_all()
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
@_with_store
async def ws_category_move(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Kategorie umhängen bzw. umsortieren."""
    await store.async_move_category(msg["category_id"], msg["parent_id"], msg.get("index"))
    await _get_sync(hass).async_sync_all()  # Label-Kette der Geräte ändert sich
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
@_with_store
async def ws_category_collapse(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Eine Kategorie auf- oder zuklappen."""
    await store.async_set_collapsed(msg["category_id"], msg["collapsed"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/collapse_all",
        vol.Required("collapsed"): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_category_collapse_all(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Alle Ebenen auf einmal auf- oder zuklappen (ein Speichern, ein Event)."""
    await store.async_set_all_collapsed(msg["collapsed"])
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Geräte


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/assign",
        vol.Required("device_ids"): IDS_SCHEMA,
        # None oder "unassigned" = nach „Nicht zugeordnet“
        vol.Required("category_id"): OPTIONAL_ID_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_assign(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Geräte einer Kategorie zuordnen."""
    _require_devices(hass, msg["device_ids"])
    await store.async_assign_devices(msg["device_ids"], msg["category_id"])
    await _get_sync(hass).async_sync_all()  # Kategorie-Labels der Geräte
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/create",
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=250)),
        vol.Optional("manufacturer"): vol.Any(None, vol.All(cv.string, vol.Length(max=250))),
        vol.Optional("model"): vol.Any(None, vol.All(cv.string, vol.Length(max=250))),
        # Gleich zuordnen (je nach Ansicht, aus der heraus angelegt wird)
        vol.Optional("category_id"): OPTIONAL_ID_SCHEMA,
        vol.Optional("area_id"): OPTIONAL_ID_SCHEMA,
        vol.Optional("person_id"): OPTIONAL_ID_SCHEMA,
        vol.Optional("label_id"): OPTIONAL_ID_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Neues eigenes Gerät des Device Managers in HA anlegen.

    Es gehört zum Eintrag des Device Managers (siehe create_own_device) und
    hat zunächst keine Entitäten. Optional wird es gleich einer Kategorie,
    einem Bereich (auch Unterbereich), einer Person oder einem Label
    zugeordnet. Antwort: {"device_id": ...}
    Klappt nur die Zuordnung nicht, ist das Gerät trotzdem angelegt.
    """
    name = msg["name"].strip()
    if not name:
        raise StoreError("invalid", "Bitte einen Namen eingeben.")
    person_id = msg.get("person_id")
    _require_person(hass, person_id)
    device = create_own_device(
        hass,
        name,
        manufacturer=(msg.get("manufacturer") or "").strip() or None,
        model=(msg.get("model") or "").strip() or None,
    )
    sync = _get_sync(hass)
    ids = [device.id]
    if _is_chosen(msg.get("category_id")):
        await store.async_assign_devices(ids, msg["category_id"])
    if _is_chosen(person_id):
        await store.async_assign_person(ids, person_id)
    if _is_chosen(msg.get("area_id")):
        await sync.async_set_device_area(ids, msg["area_id"])
    if _is_chosen(msg.get("label_id")):
        await sync.async_set_device_labels(ids, [msg["label_id"]], [])
    await sync.async_sync_all()  # Kategorie-/Personen-Labels am neuen Gerät
    connection.send_result(msg["id"], {"device_id": device.id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/delete",
        vol.Required("device_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Eigenes Gerät löschen; seine Entitäten kehren zum ursprünglichen Gerät zurück."""
    await _get_engine(hass).async_delete_own_device(msg["device_id"])
    await _get_sync(hass).async_sync_all()  # verwaltete Labels aufräumen
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity/move",
        vol.Required("entity_ids"): IDS_SCHEMA,
        vol.Required("device_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_entity_move(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Entitäten einem anderen Gerät zuordnen (über die Überschreib-Mechanik)."""
    await _get_engine(hass).async_set_entity_device(msg["entity_ids"], msg["device_id"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/merge",
        vol.Required("source_ids"): IDS_SCHEMA,
        vol.Required("target_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_merge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Geräte zusammenfassen: Entitäten der Quellen gehören künftig zum Ziel."""
    await _get_engine(hass).async_merge_devices(msg["source_ids"], msg["target_id"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/unmerge",
        vol.Required("device_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_unmerge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Zusammenfassung lösen: Entitäten kehren zum Quellgerät zurück."""
    await _get_engine(hass).async_unmerge_device(msg["device_id"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/assign_person",
        vol.Required("device_ids"): IDS_SCHEMA,
        # None oder "unassigned" = nach „Ohne Person“
        vol.Required("person_id"): OPTIONAL_ID_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_assign_person(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Geräte einer Person zuordnen. Wird nur in unserem Store gespeichert."""
    _require_devices(hass, msg["device_ids"])
    _require_person(hass, msg["person_id"])
    await store.async_assign_person(msg["device_ids"], msg["person_id"])
    # Personen-Label in HA nachziehen (anlegen, an Geräte hängen, ggf. löschen)
    await _get_sync(hass).async_sync_all()
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/update_info",
        vol.Required("device_id"): cv.string,
        # "name" oder eine der Geräteinformationen (DEVICE_INFO_ATTRS)
        vol.Required("key"): vol.In(("name", *DEVICE_INFO_ATTRS)),
        # neuer Wert; "" / null = leer
        vol.Optional("value"): vol.Any(None, vol.All(cv.string, vol.Length(max=250))),
        # true = eigenen Wert entfernen, Wert der Integration gilt wieder
        vol.Optional("reset", default=False): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_update_info(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Name oder Geräteinformation eines Geräts ändern (Bearbeiten im Baum).

    Name: wird in HA als eigener Name gesetzt (wie Umbenennen in HA);
          leer oder reset = wieder der Name der Integration.
    Übrige Informationen (Hersteller, Modell, …): gehören der Integration und
          würden von ihr zurückgesetzt – deshalb über die Überschreib-Mechanik
          (Sollwert in den eigenen Daten, Original wird gemerkt).
    """
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get(msg["device_id"])
    if device is None:
        raise StoreError("not_found", "Das Gerät wurde nicht gefunden.")
    value = (msg.get("value") or "").strip() or None
    if msg["key"] == "name" and is_own_device(device):
        # Eigenes Gerät: der Gerätename selbst ist unserer (leer = unverändert)
        if value and not msg["reset"]:
            dev_reg.async_update_device(device.id, name=value, name_by_user=None)
    elif msg["key"] == "name":
        if msg["reset"] or value == device.name:
            value = None
        dev_reg.async_update_device(device.id, name_by_user=value)
    else:
        await _get_engine(hass).async_set_device_attr(
            device.id, msg["key"], value, reset=msg["reset"]
        )
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/set_description",
        vol.Required("device_id"): cv.string,
        # freier, auch mehrzeiliger Text; "" / null = keine Beschreibung
        vol.Optional("description"): vol.Any(None, vol.All(cv.string, vol.Length(max=2000))),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_set_description(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Beschreibung eines Geräts setzen – nur in den eigenen Daten, nicht in HA."""
    await store.async_set_device_description(msg["device_id"], msg.get("description"))
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Bereiche (schreiben in HA)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/set_area",
        vol.Required("device_ids"): IDS_SCHEMA,
        # None oder "unassigned" = kein Bereich
        vol.Required("area_id"): OPTIONAL_ID_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_set_area(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Bereich von Geräten in HA setzen."""
    area_id = msg["area_id"] if _is_chosen(msg["area_id"]) else None
    await _get_sync(hass).async_set_device_area(msg["device_ids"], area_id)
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/create_sub",
        vol.Required("parent_id"): cv.string,
        vol.Required("name"): NAME_SCHEMA,  # Kurzname, z. B. „Bett links“
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("color"): DEFAULT_COLOR_SCHEMA,  # Label-Farbe (Label-Modus)
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_area_create_sub(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Unterbereich anlegen (wird in HA als „Haupt · Kurz“ angelegt)."""
    area_id = await _get_sync(hass).async_create_sub_area(
        msg["parent_id"], msg["name"], msg.get("icon"), msg.get("color")
    )
    connection.send_result(msg["id"], {"area_id": area_id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/update_sub",
        vol.Required("area_id"): cv.string,
        vol.Optional("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("color"): DEFAULT_COLOR_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_area_update_sub(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Kurzname/Icon eines Unterbereichs ändern."""
    await _get_sync(hass).async_update_sub_area(
        msg["area_id"], msg.get("name"), msg.get("icon"), msg.get("color", UNCHANGED)
    )
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/delete_sub",
        vol.Required("area_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_area_delete_sub(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Unterbereich in HA löschen; seine Geräte kommen in den Hauptbereich."""
    await _get_sync(hass).async_delete_sub_area(msg["area_id"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/create",
        vol.Required("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("floor_id"): OPTIONAL_ID_SCHEMA,  # null/"" = keine Etage
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_area_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Hauptbereich in HA anlegen."""
    area_id = await _get_sync(hass).async_create_area(
        msg["name"], msg.get("icon"), msg.get("floor_id")
    )
    connection.send_result(msg["id"], {"area_id": area_id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/update",
        vol.Required("area_id"): cv.string,
        vol.Optional("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        # Fehlt der Schlüssel, bleibt die Etage; null/"" = keine Etage
        vol.Optional("floor_id"): OPTIONAL_ID_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_area_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Hauptbereich ändern (Unterbereiche werden mit umbenannt)."""
    await _get_sync(hass).async_update_area(
        msg["area_id"], msg.get("name"), msg.get("icon"), msg.get("floor_id", UNCHANGED)
    )
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/move",
        vol.Required("area_id"): cv.string,
        # Hauptbereich (→ wird Unterbereich) oder null (→ wird Hauptbereich)
        vol.Required("parent_id"): OPTIONAL_ID_SCHEMA,
        # nur bei parent_id null: Etage setzen (null/"" = keine); fehlt = unverändert
        vol.Optional("floor_id"): OPTIONAL_ID_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_area_move(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Bereich umhängen: zum Unterbereich, zum Hauptbereich, auf eine andere Etage."""
    await _get_sync(hass).async_move_area(
        msg["area_id"], msg["parent_id"], msg.get("floor_id", UNCHANGED)
    )
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/delete",
        vol.Required("area_id"): cv.string,
        vol.Optional("delete_subs", default=True): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_area_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Hauptbereich in HA löschen, wahlweise samt Unterbereichen."""
    await _get_sync(hass).async_delete_area(msg["area_id"], msg["delete_subs"])
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Labels (schreiben in HA)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/set_labels",
        vol.Required("device_ids"): IDS_SCHEMA,
        vol.Optional("add", default=[]): [cv.string],
        vol.Optional("remove", default=[]): [cv.string],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_set_labels(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Normale Labels an Geräten hinzufügen/entfernen (Personen-Labels nicht)."""
    await _get_sync(hass).async_set_device_labels(msg["device_ids"], msg["add"], msg["remove"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity/set_labels",
        vol.Required("entity_ids"): IDS_SCHEMA,
        vol.Optional("add", default=[]): [cv.string],
        vol.Optional("remove", default=[]): [cv.string],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_entity_set_labels(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Normale Labels an Entitäten hinzufügen/entfernen (direkt in HA)."""
    await _get_sync(hass).async_set_entity_labels(msg["entity_ids"], msg["add"], msg["remove"])
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/label/create",
        vol.Required("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("color"): COLOR_SCHEMA,
        vol.Optional("description"): DESCRIPTION_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_label_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Label in HA anlegen."""
    label_id = await _get_sync(hass).async_create_label(
        msg["name"], msg.get("icon"), msg.get("color"), msg.get("description")
    )
    connection.send_result(msg["id"], {"label_id": label_id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/label/update",
        vol.Required("label_id"): cv.string,
        vol.Optional("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("color"): COLOR_SCHEMA,
        vol.Optional("description"): DESCRIPTION_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_label_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Label umbenennen bzw. Icon/Farbe ändern."""
    await _get_sync(hass).async_update_label(
        msg["label_id"], msg.get("name"), msg.get("icon"), msg.get("color"), msg.get("description")
    )
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/label/delete",
        vol.Required("label_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_label_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Label in HA löschen (wird auch von allen Geräten und Entitäten entfernt)."""
    await _get_sync(hass).async_delete_label(msg["label_id"])
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Personen


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/person/update",
        vol.Required("person_id"): cv.string,
        # Jeweils: fehlt = unverändert, "" / null = keins
        vol.Optional("color"): COLOR_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_person_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Farbe/Icon einer Person setzen (bei uns gespeichert, aufs Personen-Label übertragen)."""
    # Keine Prüfung, ob es die Person gibt: Direkt nach dem Anlegen (person/create
    # von HA) existiert ihre Entität evtl. noch nicht. Eine Farbe für eine
    # unbekannte ID schadet nicht.
    await store.async_set_person_style(
        msg["person_id"], msg.get("color", UNCHANGED), msg.get("icon", UNCHANGED)
    )
    await _get_sync(hass).async_sync_all()
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Einstellungen


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/settings/preview",
        vol.Required("settings"): SETTINGS_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_settings_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Was würde sich in HA ändern, wenn diese Einstellungen gälten? (Liste von Sätzen)"""
    connection.send_result(
        msg["id"], {"changes": _get_sync(hass).async_preview_settings(msg["settings"])}
    )


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/settings/save",
        vol.Required("settings"): SETTINGS_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_settings_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Einstellungen übernehmen (wandelt Unterbereiche bei Bedarf um, gleicht Labels ab)."""
    settings = await _get_sync(hass).async_apply_settings(msg["settings"])
    connection.send_result(msg["id"], settings)


# ---------------------------------------------------------------------- Device Tools


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/device_tools/inventory"})
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_tools_inventory(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Alle Änderungen der Integration Device Tools auflisten (nur lesen).

    Je Eintrag zusätzlich "imported": wann er in den Device Manager übernommen
    wurde (oder null).
    """
    inventory = await async_device_tools_inventory(hass)
    imported = store.overrides["imported"]
    for item in inventory["entries"]:
        item["imported"] = (imported.get(item["entry_id"]) or {}).get("at")
    inventory["overrides"] = _get_engine(hass).status()
    connection.send_result(msg["id"], inventory)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/overrides/set_active",
        vol.Required("active"): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_overrides_set_active(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Überschreiben ein-/ausschalten. Ein geht nur ohne Device-Tools-Einträge;
    Aus schreibt alle Originalwerte zurück."""
    if msg["active"] and restart_pending(hass, store):
        raise StoreError(
            "restart_pending",
            "Erst Home Assistant neu starten – Device Tools wurde gerade entfernt, "
            "die echten Originalwerte stehen erst nach dem Neustart fest.",
        )
    engine = _get_engine(hass)
    await engine.async_set_active(msg["active"], len(hass.config_entries.async_entries(DT_DOMAIN)))
    connection.send_result(msg["id"], engine.status())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/overrides/overview"})
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_overrides_overview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Eigene Sollwerte mit Original und aktuellem Wert (⇄-Übersicht)."""
    result = _get_engine(hass).overview()
    result["device_tools_entries"] = len(hass.config_entries.async_entries(DT_DOMAIN))
    result["restart_pending"] = restart_pending(hass, store)
    connection.send_result(msg["id"], result)


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/device_tools/import"})
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_device_tools_import(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Sollwerte aller Device-Tools-Einträge in den eigenen Speicher übernehmen.

    In HA wird dabei nichts geändert (die Mechanik ist noch nicht aktiv).
    Erneutes Übernehmen ersetzt den vorigen Stand.
    """
    if store.overrides["active"]:
        # Nach dem Umstieg würde ein erneutes Übernehmen die eigenen Daten leeren
        raise StoreError(
            "overrides_active", "Das Überschreiben ist aktiv – Übernehmen ist nicht mehr möglich."
        )
    result = build_import(hass, await async_device_tools_inventory(hass))
    await store.async_import_overrides(result["devices"], result["entities"], result["imported"])
    connection.send_result(
        msg["id"],
        {
            "devices": len(result["devices"]),
            "entities": len(result["entities"]),
            "entries": len(result["imported"]),
            "skipped": result["skipped"],
        },
    )


# ---------------------------------------------------------------------- Import-Assistent Device Tools


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/import/device_tools/status"})
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_import_dt_status(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Stand des Umstiegs (der Assistent leitet daraus die Schritte ab)."""
    connection.send_result(msg["id"], await async_wizard_status(hass, store, _get_engine(hass)))


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/import/device_tools/create_devices"})
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_import_dt_create_devices(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Eigene Geräte für die von Device Tools angelegten Geräte anlegen."""
    created = await async_create_own_devices(hass, store, _get_sync(hass))
    connection.send_result(msg["id"], {"created": created})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/import/device_tools/remove_entries"})
@websocket_api.require_admin
@websocket_api.async_response
@_with_store
async def ws_import_dt_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    store: DeviceManagerStore,
) -> None:
    """Alle Einträge von Device Tools löschen (Device Tools nimmt seine Änderungen zurück)."""
    removed = await async_remove_device_tools_entries(hass, store)
    connection.send_result(msg["id"], {"removed": removed})
