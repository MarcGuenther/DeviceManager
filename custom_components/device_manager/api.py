"""WebSocket-Befehle, über die das Panel mit dem Backend spricht.

Jeder Befehl ist eine Funktion mit Dekoratoren (C#: ungefähr wie Attribute an
einer Controller-Action):
- websocket_command: Name des Befehls ("type") und Schema der Parameter
- require_admin:     nur für Administratoren
- async_response:    die Funktion ist async (darf also awaiten, z. B. Speichern)

Das Panel ruft sie mit hass.callWS({type: "device_manager/...", ...}) auf.
"""

from __future__ import annotations

import uuid
from typing import Any

import voluptuous as vol

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import async_get_integrations

from .const import DOMAIN, MAX_NAME_LENGTH, OFFER_VIEWS, UNASSIGNED_ID
from .device_tools_import import async_device_tools_inventory, build_import
from .ha_sync import HaSync, get_persons
from .overrides import is_own_device
from .migration import (
    async_create_own_devices,
    async_remove_device_tools_entries,
    async_wizard_status,
    restart_pending,
)
from .store import UNCHANGED, DeviceManagerStore, StoreError

# Name: Text, 1–50 Zeichen. Icon: leer (= Standard) oder "prefix:name", z. B. mdi:lightbulb
NAME_SCHEMA = vol.All(cv.string, vol.Length(min=1, max=MAX_NAME_LENGTH))
ICON_SCHEMA = vol.Any(None, "", cv.icon)
# Übergeordnete Kategorie: null (= Hauptkategorie) oder eine Kategorie-ID
PARENT_SCHEMA = vol.Any(None, cv.string)
# „Geräte anbieten für …“: je Ansicht true/false/null (null = wie übergeordnet)
OFFER_SCHEMA = vol.Schema({vol.Optional(view): vol.Any(None, cv.boolean) for view in OFFER_VIEWS})

# Geräteinformationen, die der Baum im Panel zeigt und bearbeiten lässt
# (der Name kommt extra: er wird in HA direkt als eigener Name gesetzt)
DEVICE_INFO_ATTRS = ("manufacturer", "model", "model_id", "sw_version", "hw_version", "serial_number")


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


def _get_sync(hass: HomeAssistant) -> HaSync:
    """Abgleich mit HA (wird zusammen mit dem Store angelegt, siehe __init__.py)."""
    return hass.data[DOMAIN]["sync"]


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

    sync = _get_sync(hass)
    # Labels, die der Device Manager pflegt (Personen, Kategorien, Unterbereiche),
    # werden in der Label-Ansicht ausgeblendet (auch an den Geräten)
    managed_ids = sync.managed_label_ids()
    own_overrides = store.overrides["devices"]
    orig_devices = store.overrides["originals"]["devices"]
    # Zusammengefasste (leere) Geräte – nur bei aktiver Mechanik wirklich leer
    engine = hass.data[DOMAIN]["engine"]
    merged_into = engine.merge_sources() if engine.active else {}

    # Integration je Gerät (für die Geräteseite: Logo und Name), über den
    # wichtigsten Konfigurationseintrag des Geräts
    def _entry_domain(device: dr.DeviceEntry) -> str | None:
        entry_id = getattr(device, "primary_config_entry", None) or next(iter(device.config_entries), None)
        entry = hass.config_entries.async_get_entry(entry_id) if entry_id else None
        return entry.domain if entry else None

    domains = {device.id: _entry_domain(device) for device in all_devices}
    integration_names: dict[str, str] = {}
    wanted = {d for d in domains.values() if d}
    if wanted:
        for domain, integration in (await async_get_integrations(hass, wanted)).items():
            integration_names[domain] = getattr(integration, "name", None) or domain

    devices = [
        {
            "id": device.id,
            # Wie HA selbst: vom Nutzer vergebener Name, sonst Name der Integration
            "name": device.name_by_user or device.name or "(ohne Namen)",
            "name_original": device.name,  # Name der Integration
            "renamed": bool(device.name_by_user),
            # vom Device Manager angelegt: Werte werden direkt gesetzt, nie überschrieben
            "own": is_own_device(device),
            "disabled": device.disabled_by is not None,
            # in ein anderes Gerät zusammengefasst → im Baum ausgeblendet
            "merged_into": merged_into.get(device.id),
            "category_id": store.category_of(device.id),
            # Bereich aus HA – oder der Label-Unterbereich, zu dem es gehört
            "area_id": sync.panel_device_area(device),
            "labels": sorted(device.labels - managed_ids),
            # Person kommt aus unserem eigenen Store
            "person_id": store.person_of(device.id),
            # Geräteinformationen für den Baum; overridden = vom Device Manager überschrieben
            "info": {key: _info_value(getattr(device, key, None)) for key in DEVICE_INFO_ATTRS},
            # eigene Beschreibung (nur in den Daten des Device Managers)
            "description": store.device_descriptions.get(device.id),
            # Für die eigene Geräteseite
            "via_device_id": device.via_device_id,
            "configuration_url": device.configuration_url,
            "integration": domains.get(device.id),
            "integration_name": integration_names.get(domains.get(device.id) or ""),
            "overridden": sorted(
                key
                for key in ((own_overrides.get(device.id) or {}).get("attrs") or {})
                if key in DEVICE_INFO_ATTRS
            ),
            # gemerkte Werte der Integration zu den überschriebenen Feldern
            # (fehlt ein Schlüssel, ist das Original unbekannt)
            "info_original": {
                key: _info_value(value)
                for key, value in (orig_devices.get(device.id) or {}).items()
                if key in DEVICE_INFO_ATTRS
            },
        }
        for device in all_devices
    ]

    # Entitäten mit Gerät (für die Unterebenen der Geräte im Baum), auch
    # deaktivierte und ausgeblendete – wie auf der Geräteseite von HA.
    # moved: vom Device Manager an dieses Gerät verschoben (gemerktes
    # Original-Gerät weicht ab); moved_from = ursprüngliches Gerät (oder None)
    orig_entities = store.overrides["originals"]["entities"]

    def _moved(entry: er.RegistryEntry) -> dict[str, Any]:
        stored = orig_entities.get(entry.id) or {}
        if "device_id" in stored and stored["device_id"] != entry.device_id:
            return {"moved": True, "moved_from": stored["device_id"]}
        return {}

    entities = [
        {
            **_moved(entry),
            "id": entry.entity_id,
            "device_id": entry.device_id,
            "name": entry.name or entry.original_name,
            "icon": entry.icon or entry.original_icon,
            "category": entry.entity_category.value if entry.entity_category else None,
            "disabled": entry.disabled_by is not None,
            "hidden": entry.hidden_by is not None,
            # eigene Labels der Entität (ohne die vom Device Manager gepflegten)
            "labels": sorted(entry.labels - managed_ids),
        }
        for entry in er.async_get(hass).entities.values()
        if entry.device_id
    ]

    # Bereiche von HA plus Unterbereiche (je nach Einstellung eigene HA-Bereiche
    # oder nur bei uns), mit Hauptbereich und Kurzname für den Baum im Panel
    areas = sync.panel_areas()
    # Etagen für die Auswahl im Bereich-Dialog (in HA-Reihenfolge: nach Ebene)
    floors = sorted(
        fr.async_get(hass).async_list_floors(),
        key=lambda f: (f.level if f.level is not None else 0, f.name.casefold()),
    )
    labels = [
        {
            "id": label.label_id,
            "name": label.name,
            "icon": label.icon,
            "color": label.color,
            "description": label.description,
        }
        for label in lr.async_get(hass).async_list_labels()
        if label.label_id not in managed_ids
    ]

    connection.send_result(
        msg["id"],
        {
            "version": hass.data[DOMAIN]["version"],
            "categories": store.categories,
            "unassigned_collapsed": store.unassigned_collapsed,
            "devices": devices,
            "entities": entities,
            "areas": areas,
            "labels": labels,
            # Personen von HA, ergänzt um die bei uns gespeicherte Farbe
            "persons": [
                {
                    **p,
                    "color": store.person_colors.get(p["id"]),
                    # eigenes Icon (bei uns gespeichert) vor dem Icon aus HA
                    "icon": store.person_icons.get(p["id"]) or p["icon"],
                    "own_icon": store.person_icons.get(p["id"]),
                }
                for p in get_persons(hass)
            ],
            "floors": [{"id": f.floor_id, "name": f.name, "icon": f.icon} for f in floors],
            "settings": store.settings,
        },
    )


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
        vol.Optional("color"): vol.Any(None, "", cv.string),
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
            msg["name"],
            msg.get("icon"),
            msg.get("parent_id"),
            msg.get("offer"),
            msg.get("ha_label"),
            msg.get("color"),
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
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
        vol.Optional("color"): vol.Any(None, "", cv.string),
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
            offer=msg.get("offer"),
            ha_label=msg.get("ha_label", UNCHANGED),
            color=msg.get("color", UNCHANGED),
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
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


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/category/collapse_all",
        vol.Required("collapsed"): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_category_collapse_all(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Alle Ebenen auf einmal auf- oder zuklappen (ein Speichern, ein Event)."""
    if (store := _get_store(hass, connection, msg)) is None:
        return
    await store.async_set_all_collapsed(msg["collapsed"])
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Geräte


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/assign",
        # Ein oder mehrere Geräte (Mehrfachauswahl) – ein Speichervorgang
        vol.Required("device_ids"): vol.All([cv.string], vol.Length(min=1)),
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
    """Geräte einer Kategorie zuordnen."""
    if (store := _get_store(hass, connection, msg)) is None:
        return
    registry = dr.async_get(hass)
    if any(registry.async_get(device_id) is None for device_id in msg["device_ids"]):
        connection.send_error(msg["id"], "not_found", "Ein Gerät wurde nicht gefunden.")
        return
    try:
        await store.async_assign_devices(msg["device_ids"], msg["category_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    await _get_sync(hass).async_sync_all()  # Kategorie-Labels der Geräte
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/create",
        vol.Required("name"): vol.All(cv.string, vol.Length(min=1, max=250)),
        vol.Optional("manufacturer"): vol.Any(None, vol.All(cv.string, vol.Length(max=250))),
        vol.Optional("model"): vol.Any(None, vol.All(cv.string, vol.Length(max=250))),
        # Gleich zuordnen (je nach Ansicht, aus der heraus angelegt wird)
        vol.Optional("category_id"): vol.Any(None, cv.string),
        vol.Optional("area_id"): vol.Any(None, cv.string),
        vol.Optional("person_id"): vol.Any(None, cv.string),
        vol.Optional("label_id"): vol.Any(None, cv.string),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Neues eigenes Gerät des Device Managers in HA anlegen.

    Es gehört zum Eintrag des Device Managers (Kennung (DOMAIN, uuid)) und
    hat zunächst keine Entitäten. Optional wird es gleich einer Kategorie,
    einem Bereich (auch Unterbereich), einer Person oder einem Label
    zugeordnet. Antwort: {"device_id": ...}
    """
    if (store := _get_store(hass, connection, msg)) is None:
        return
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        connection.send_error(msg["id"], "not_ready", "Device Manager ist nicht eingerichtet.")
        return
    name = msg["name"].strip()
    if not name:
        connection.send_error(msg["id"], "invalid", "Bitte einen Namen eingeben.")
        return
    person_id = msg.get("person_id")
    if person_id not in (None, UNASSIGNED_ID) and person_id not in {p["id"] for p in get_persons(hass)}:
        connection.send_error(msg["id"], "not_found", "Die Person wurde nicht gefunden.")
        return
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get_or_create(
        config_entry_id=entries[0].entry_id,
        identifiers={(DOMAIN, uuid.uuid4().hex)},
        name=name,
        manufacturer=(msg.get("manufacturer") or "").strip() or None,
        model=(msg.get("model") or "").strip() or None,
    )
    sync = _get_sync(hass)
    ids = [device.id]
    try:
        if msg.get("category_id") not in (None, UNASSIGNED_ID):
            await store.async_assign_devices(ids, msg["category_id"])
        if person_id not in (None, UNASSIGNED_ID):
            await store.async_assign_person(ids, person_id)
        if msg.get("area_id") not in (None, UNASSIGNED_ID):
            await sync.async_set_device_area(ids, msg["area_id"])
        if msg.get("label_id") not in (None, UNASSIGNED_ID):
            await sync.async_set_device_labels(ids, [msg["label_id"]], [])
    except StoreError as err:
        # Gerät ist angelegt, nur die Zuordnung klappte nicht
        connection.send_error(msg["id"], err.code, str(err))
        return
    await sync.async_sync_all()  # Kategorie-/Personen-Labels am neuen Gerät
    connection.send_result(msg["id"], {"device_id": device.id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity/move",
        # Eine oder mehrere Entitäten (Mehrfachauswahl im Baum)
        vol.Required("entity_ids"): vol.All([cv.string], vol.Length(min=1)),
        vol.Required("device_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_entity_move(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Entitäten einem anderen Gerät zuordnen (über die Überschreib-Mechanik)."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await hass.data[DOMAIN]["engine"].async_set_entity_device(msg["entity_ids"], msg["device_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/merge",
        vol.Required("source_ids"): vol.All([cv.string], vol.Length(min=1)),
        vol.Required("target_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_merge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Geräte zusammenfassen: Entitäten der Quellen gehören künftig zum Ziel."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await hass.data[DOMAIN]["engine"].async_merge_devices(msg["source_ids"], msg["target_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/unmerge",
        vol.Required("device_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_unmerge(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Zusammenfassung lösen: Entitäten kehren zum Quellgerät zurück."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await hass.data[DOMAIN]["engine"].async_unmerge_device(msg["device_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/assign_person",
        # Ein oder mehrere Geräte (Mehrfachauswahl im Hinzufügen-Fenster)
        vol.Required("device_ids"): vol.All([cv.string], vol.Length(min=1)),
        # None oder "unassigned" = nach „Ohne Person“
        vol.Required("person_id"): vol.Any(None, cv.string),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_assign_person(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Geräte einer Person zuordnen. Wird nur in unserem Store gespeichert."""
    if (store := _get_store(hass, connection, msg)) is None:
        return
    registry = dr.async_get(hass)
    if any(registry.async_get(device_id) is None for device_id in msg["device_ids"]):
        connection.send_error(msg["id"], "not_found", "Ein Gerät wurde nicht gefunden.")
        return
    person_id = msg["person_id"]
    if person_id not in (None, UNASSIGNED_ID) and person_id not in {
        p["id"] for p in get_persons(hass)
    }:
        connection.send_error(msg["id"], "not_found", "Die Person wurde nicht gefunden.")
        return
    await store.async_assign_person(msg["device_ids"], person_id)
    # Personen-Label in HA nachziehen (anlegen, an Geräte hängen, ggf. löschen)
    await _get_sync(hass).async_sync_all()
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Bereiche (schreiben in HA)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/set_area",
        vol.Required("device_ids"): vol.All([cv.string], vol.Length(min=1)),
        # None oder "unassigned" = kein Bereich
        vol.Required("area_id"): vol.Any(None, cv.string),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_set_area(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Bereich von Geräten in HA setzen."""
    if _get_store(hass, connection, msg) is None:
        return
    area_id = None if msg["area_id"] in (None, UNASSIGNED_ID) else msg["area_id"]
    try:
        await _get_sync(hass).async_set_device_area(msg["device_ids"], area_id)
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/create_sub",
        vol.Required("parent_id"): cv.string,
        vol.Required("name"): NAME_SCHEMA,  # Kurzname, z. B. „Bett links“
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("color"): vol.Any(None, "", cv.string),  # Label-Farbe (Label-Modus)
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_area_create_sub(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Unterbereich anlegen (wird in HA als „Haupt · Kurz“ angelegt)."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        area_id = await _get_sync(hass).async_create_sub_area(
            msg["parent_id"], msg["name"], msg.get("icon"), msg.get("color")
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], {"area_id": area_id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/update_sub",
        vol.Required("area_id"): cv.string,
        vol.Optional("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("color"): vol.Any(None, "", cv.string),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_area_update_sub(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Kurzname/Icon eines Unterbereichs ändern."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_update_sub_area(
            msg["area_id"], msg.get("name"), msg.get("icon"), msg.get("color", UNCHANGED)
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/delete_sub",
        vol.Required("area_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_area_delete_sub(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Unterbereich in HA löschen; seine Geräte kommen in den Hauptbereich."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_delete_sub_area(msg["area_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/create",
        vol.Required("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        vol.Optional("floor_id"): vol.Any(None, cv.string),  # null/"" = keine Etage
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_area_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Hauptbereich in HA anlegen."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        area_id = await _get_sync(hass).async_create_area(
            msg["name"], msg.get("icon"), msg.get("floor_id")
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], {"area_id": area_id})


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/update",
        vol.Required("area_id"): cv.string,
        vol.Optional("name"): NAME_SCHEMA,
        vol.Optional("icon"): ICON_SCHEMA,
        # Fehlt der Schlüssel, bleibt die Etage; null/"" = keine Etage
        vol.Optional("floor_id"): vol.Any(None, cv.string),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_area_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Hauptbereich ändern (Unterbereiche werden mit umbenannt)."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_update_area(
            msg["area_id"], msg.get("name"), msg.get("icon"), msg.get("floor_id", UNCHANGED)
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/area/move",
        vol.Required("area_id"): cv.string,
        # Hauptbereich (→ wird Unterbereich) oder null (→ wird Hauptbereich)
        vol.Required("parent_id"): vol.Any(None, cv.string),
        # nur bei parent_id null: Etage setzen (null/"" = keine); fehlt = unverändert
        vol.Optional("floor_id"): vol.Any(None, cv.string),
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_area_move(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Bereich umhängen: zum Unterbereich, zum Hauptbereich, auf eine andere Etage."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_move_area(
            msg["area_id"], msg["parent_id"], msg.get("floor_id", UNCHANGED)
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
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
async def ws_area_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Hauptbereich in HA löschen, wahlweise samt Unterbereichen."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_delete_area(msg["area_id"], msg["delete_subs"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Labels (schreiben in HA)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/device/set_labels",
        vol.Required("device_ids"): vol.All([cv.string], vol.Length(min=1)),
        vol.Optional("add", default=[]): [cv.string],
        vol.Optional("remove", default=[]): [cv.string],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_set_labels(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Normale Labels an Geräten hinzufügen/entfernen (Personen-Labels nicht)."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_set_device_labels(msg["device_ids"], msg["add"], msg["remove"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/entity/set_labels",
        vol.Required("entity_ids"): vol.All([cv.string], vol.Length(min=1)),
        vol.Optional("add", default=[]): [cv.string],
        vol.Optional("remove", default=[]): [cv.string],
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_entity_set_labels(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Normale Labels an Entitäten hinzufügen/entfernen (direkt in HA)."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_set_entity_labels(msg["entity_ids"], msg["add"], msg["remove"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


def _info_value(value: Any) -> str | None:
    """Geräteinformation als Text (None/"" = nicht gesetzt)."""
    if value is None or value == "":
        return None
    return str(value)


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
async def ws_device_update_info(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Name oder Geräteinformation eines Geräts ändern (Bearbeiten im Baum).

    Name: wird in HA als eigener Name gesetzt (wie Umbenennen in HA);
          leer oder reset = wieder der Name der Integration.
    Übrige Informationen (Hersteller, Modell, …): gehören der Integration und
          würden von ihr zurückgesetzt – deshalb über die Überschreib-Mechanik
          (Sollwert in den eigenen Daten, Original wird gemerkt).
    """
    if _get_store(hass, connection, msg) is None:
        return
    dev_reg = dr.async_get(hass)
    device = dev_reg.async_get(msg["device_id"])
    if device is None:
        connection.send_error(msg["id"], "not_found", "Das Gerät gibt es nicht mehr.")
        return
    value = (msg.get("value") or "").strip() or None
    if msg["key"] == "name" and is_own_device(device):
        # Eigenes Gerät: der Gerätename selbst ist unserer (leer = unverändert)
        if value and not msg["reset"]:
            dev_reg.async_update_device(device.id, name=value, name_by_user=None)
        connection.send_result(msg["id"])
        return
    if msg["key"] == "name":
        if msg["reset"] or value == device.name:
            value = None
        dev_reg.async_update_device(device.id, name_by_user=value)
        connection.send_result(msg["id"])
        return
    try:
        await hass.data[DOMAIN]["engine"].async_set_device_attr(
            device.id, msg["key"], value, reset=msg["reset"]
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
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
async def ws_device_set_description(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Beschreibung eines Geräts setzen – nur in den eigenen Daten, nicht in HA."""
    store = _get_store(hass, connection, msg)
    if store is None:
        return
    await store.async_set_device_description(msg["device_id"], msg.get("description"))
    connection.send_result(msg["id"])


# Label-Farbe: Name aus der HA-Farbpalette (z. B. "red", "light-blue") oder
# "#rrggbb"; "" = keine Farbe
COLOR_SCHEMA = vol.Any(None, "", vol.All(cv.string, vol.Match(r"^(#[0-9a-fA-F]{6}|[a-z-]+)$")))
# Label-Beschreibung: freier Text, "" = keine
DESCRIPTION_SCHEMA = vol.Any(None, vol.All(cv.string, vol.Length(max=500)))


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
async def ws_label_create(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Label in HA anlegen."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        label_id = await _get_sync(hass).async_create_label(
            msg["name"], msg.get("icon"), msg.get("color"), msg.get("description")
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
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
async def ws_label_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Label umbenennen bzw. Icon/Farbe ändern."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_update_label(
            msg["label_id"], msg.get("name"), msg.get("icon"), msg.get("color"), msg.get("description")
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"])


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/label/delete",
        vol.Required("label_id"): cv.string,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_label_delete(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Label in HA löschen (wird auch von allen Geräten und Entitäten entfernt)."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        await _get_sync(hass).async_delete_label(msg["label_id"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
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
async def ws_person_update(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Farbe/Icon einer Person setzen (bei uns gespeichert, aufs Personen-Label übertragen)."""
    if (store := _get_store(hass, connection, msg)) is None:
        return
    # Keine Prüfung, ob es die Person gibt: Direkt nach dem Anlegen (person/create
    # von HA) existiert ihre Entität evtl. noch nicht. Eine Farbe für eine
    # unbekannte ID schadet nicht.
    await store.async_set_person_style(
        msg["person_id"], msg.get("color", UNCHANGED), msg.get("icon", UNCHANGED)
    )
    await _get_sync(hass).async_sync_all()
    connection.send_result(msg["id"])


# ---------------------------------------------------------------------- Einstellungen

SETTINGS_SCHEMA = vol.Schema(
    {
        vol.Optional("subarea_mode"): vol.In(["prefixed", "own_name", "label", "none"]),
        vol.Optional("subarea_color"): vol.Any(None, "", cv.string),
        vol.Optional("person_labels"): cv.boolean,
        vol.Optional("category_labels"): cv.boolean,
        vol.Optional("category_color"): vol.Any(None, "", cv.string),
        vol.Optional("show_counts"): cv.boolean,
    }
)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/settings/preview",
        vol.Required("settings"): SETTINGS_SCHEMA,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_settings_preview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Was würde sich in HA ändern, wenn diese Einstellungen gälten? (Liste von Sätzen)"""
    if _get_store(hass, connection, msg) is None:
        return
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
async def ws_settings_save(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Einstellungen übernehmen (wandelt Unterbereiche bei Bedarf um, gleicht Labels ab)."""
    if _get_store(hass, connection, msg) is None:
        return
    try:
        settings = await _get_sync(hass).async_apply_settings(msg["settings"])
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], settings)


# ---------------------------------------------------------------------- Device Tools


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/device_tools/inventory"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_tools_inventory(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Alle Änderungen der Integration Device Tools auflisten (nur lesen).

    Je Eintrag zusätzlich "imported": wann er in den Device Manager übernommen
    wurde (oder null).
    """
    if (store := _get_store(hass, connection, msg)) is None:
        return
    inventory = await async_device_tools_inventory(hass)
    imported = store.overrides["imported"]
    for item in inventory["entries"]:
        item["imported"] = (imported.get(item["entry_id"]) or {}).get("at")
    inventory["overrides"] = hass.data[DOMAIN]["engine"].status()
    connection.send_result(msg["id"], inventory)


@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/overrides/set_active",
        vol.Required("active"): cv.boolean,
    }
)
@websocket_api.require_admin
@websocket_api.async_response
async def ws_overrides_set_active(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Überschreiben ein-/ausschalten. Ein geht nur ohne Device-Tools-Einträge;
    Aus schreibt alle Originalwerte zurück."""
    if _get_store(hass, connection, msg) is None:
        return
    engine = hass.data[DOMAIN]["engine"]
    if msg["active"] and restart_pending(hass, hass.data[DOMAIN]["store"]):
        connection.send_error(
            msg["id"],
            "restart_pending",
            "Erst Home Assistant neu starten – Device Tools wurde gerade entfernt, "
            "die echten Originalwerte stehen erst nach dem Neustart fest.",
        )
        return
    try:
        await engine.async_set_active(
            msg["active"], len(hass.config_entries.async_entries("device_tools"))
        )
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], engine.status())


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/overrides/overview"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_overrides_overview(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Eigene Sollwerte mit Original und aktuellem Wert (⇄-Übersicht)."""
    if _get_store(hass, connection, msg) is None:
        return
    result = hass.data[DOMAIN]["engine"].overview()
    result["device_tools_entries"] = len(hass.config_entries.async_entries("device_tools"))
    result["restart_pending"] = restart_pending(hass, hass.data[DOMAIN]["store"])
    connection.send_result(msg["id"], result)


# ---------------------------------------------------------------------- Import-Assistent Device Tools


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/import/device_tools/status"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_import_dt_status(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Stand des Umstiegs (der Assistent leitet daraus die Schritte ab)."""
    if (store := _get_store(hass, connection, msg)) is None:
        return
    connection.send_result(
        msg["id"], await async_wizard_status(hass, store, hass.data[DOMAIN]["engine"])
    )


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/import/device_tools/create_devices"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_import_dt_create_devices(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Eigene Geräte für die von Device Tools angelegten Geräte anlegen."""
    if (store := _get_store(hass, connection, msg)) is None:
        return
    try:
        created = await async_create_own_devices(hass, store, _get_sync(hass))
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], {"created": created})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/import/device_tools/remove_entries"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_import_dt_remove(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Alle Einträge von Device Tools löschen (Device Tools nimmt seine Änderungen zurück)."""
    if (store := _get_store(hass, connection, msg)) is None:
        return
    try:
        removed = await async_remove_device_tools_entries(hass, store)
    except StoreError as err:
        connection.send_error(msg["id"], err.code, str(err))
        return
    connection.send_result(msg["id"], {"removed": removed})


@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/device_tools/import"})
@websocket_api.require_admin
@websocket_api.async_response
async def ws_device_tools_import(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Sollwerte aller Device-Tools-Einträge in den eigenen Speicher übernehmen.

    In HA wird dabei nichts geändert (die Mechanik ist noch nicht aktiv).
    Erneutes Übernehmen ersetzt den vorigen Stand.
    """
    if (store := _get_store(hass, connection, msg)) is None:
        return
    if store.overrides["active"]:
        # Nach dem Umstieg würde ein erneutes Übernehmen die eigenen Daten leeren
        connection.send_error(
            msg["id"], "overrides_active", "Das Überschreiben ist aktiv – Übernehmen ist nicht mehr möglich."
        )
        return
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
