"""Daten fürs Panel: alles, was die Seitenleiste und die Geräteseite anzeigen.

Reines Lesen und Aufbereiten (Ausnahme: Zuordnungen gelöschter Geräte werden
vorher aufgeräumt). Das Panel holt das Ergebnis mit dem Befehl
device_manager/data (api.py) und lädt neu, wenn sich etwas ändert.
"""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers import label_registry as lr
from homeassistant.loader import async_get_integrations

from .const import DEVICE_INFO_ATTRS, DOMAIN
from .managed_labels import (
    category_is_label,
    managed_label_ids,
    person_label_color,
    sub_area_label_color,
)
from .naming import sub_area_name
from .overrides import OverrideEngine
from .store import SUBAREA_LABEL, DeviceManagerStore
from .util import NO_NAME, device_name, get_persons, is_own_device


async def async_build_panel_data(
    hass: HomeAssistant, store: DeviceManagerStore, engine: OverrideEngine
) -> dict[str, Any]:
    """Kategorien, Geräte, Entitäten, Bereiche, Labels, Personen, Etagen, Einstellungen."""
    all_devices = list(dr.async_get(hass).devices.values())
    # Zuordnungen von gelöschten Geräten/Kategorien aufräumen.
    # Hinweis: Die IDs explizit aus den DeviceEntry-Objekten holen. set(devices)
    # liefert in neueren HA-Versionen nicht die Schlüssel (anders als bei dict).
    await store.async_cleanup({device.id for device in all_devices})

    # Labels, die der Device Manager pflegt (Personen, Kategorien, Unterbereiche),
    # werden in der Label-Ansicht ausgeblendet (auch an Geräten und Entitäten)
    managed_ids = managed_label_ids(store)
    return {
        "version": hass.data[DOMAIN]["version"],
        "categories": _categories(store),
        "unassigned_collapsed": store.unassigned_collapsed,
        "devices": await _async_devices(hass, store, engine, all_devices, managed_ids),
        "entities": _entities(hass, store, managed_ids),
        "areas": _areas(hass, store),
        "labels": _labels(hass, managed_ids),
        "persons": _persons(hass, store),
        "floors": _floors(hass),
        "settings": store.settings,
    }


# Label-Aussehen: Jede Gruppe (Kategorie, Bereich, Label, Person) bekommt
#   as_label     wird sie in HA gerade als Label abgebildet? → im Panel als Pille
#   label_color  Farbe dieses Labels (mit Erben und Standardfarben; None = keine)
# berechnet nach denselben Regeln wie die Labels in HA (managed_labels.py).


def _label_look(as_label: bool, color: str | None) -> dict[str, Any]:
    return {"as_label": as_label, "label_color": color if as_label else None}


# ---------------------------------------------------------------------- Kategorien


def _categories(store: DeviceManagerStore) -> list[dict[str, Any]]:
    """Kategorien wie gespeichert, ergänzt um
    labeled: Häkchen „Als Label in HA“ samt Erben (auch wenn Kategorie-Labels aus sind)."""
    return [
        {
            **category,
            "labeled": store.category_labeled(category["id"]),
            **_label_look(
                category_is_label(store, category["id"]), store.category_color(category["id"])
            ),
        }
        for category in store.categories
    ]


# ---------------------------------------------------------------------- Geräte


async def _async_devices(
    hass: HomeAssistant,
    store: DeviceManagerStore,
    engine: OverrideEngine,
    all_devices: list[dr.DeviceEntry],
    managed_ids: set[str],
) -> list[dict[str, Any]]:
    own_overrides = store.overrides["devices"]
    orig_devices = store.overrides["originals"]["devices"]
    # Zusammengefasste (leere) Geräte – nur bei aktiver Mechanik wirklich leer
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

    return [
        {
            "id": device.id,
            # Wie HA selbst: vom Nutzer vergebener Name, sonst Name der Integration
            "name": device_name(device) or NO_NAME,
            "name_original": device.name,  # Name der Integration
            "renamed": bool(device.name_by_user),
            # vom Device Manager angelegt: Werte werden direkt gesetzt, nie überschrieben
            "own": is_own_device(device),
            "disabled": device.disabled_by is not None,
            # in ein anderes Gerät zusammengefasst → im Baum ausgeblendet
            "merged_into": merged_into.get(device.id),
            "category_id": store.category_of(device.id),
            # Bereich aus HA – oder der Label-Unterbereich, zu dem es gehört
            "area_id": _device_area(store, device),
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


def _info_value(value: Any) -> str | None:
    """Geräteinformation als Text (None/"" = nicht gesetzt)."""
    if value is None or value == "":
        return None
    return str(value)


def _device_area(store: DeviceManagerStore, device: dr.DeviceEntry) -> str | None:
    """Bereich eines Geräts aus Sicht des Panels (Label-Unterbereich vor HA-Bereich)."""
    sid = store.sub_area_members.get(device.id)
    if sid and sid in store.sub_areas:
        return sid
    return device.area_id


# ---------------------------------------------------------------------- Entitäten


def _entities(
    hass: HomeAssistant, store: DeviceManagerStore, managed_ids: set[str]
) -> list[dict[str, Any]]:
    """Entitäten mit Gerät (für die Unterebenen der Geräte im Baum), auch
    deaktivierte und ausgeblendete – wie auf der Geräteseite von HA.

    moved: vom Device Manager an dieses Gerät verschoben (gemerktes
    Original-Gerät weicht ab); moved_from = ursprüngliches Gerät (oder None)
    """
    orig_entities = store.overrides["originals"]["entities"]

    def _moved(entry: er.RegistryEntry) -> dict[str, Any]:
        stored = orig_entities.get(entry.id) or {}
        if "device_id" in stored and stored["device_id"] != entry.device_id:
            return {"moved": True, "moved_from": stored["device_id"]}
        return {}

    return [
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


# ---------------------------------------------------------------------- Bereiche, Etagen


def _areas(hass: HomeAssistant, store: DeviceManagerStore) -> list[dict[str, Any]]:
    """Bereiche von HA plus Unterbereiche (je nach Einstellung eigene HA-Bereiche
    oder nur bei uns), einheitlich mit Hauptbereich und Kurzname für den Baum."""
    areas = ar.async_get(hass)
    area_list = list(areas.async_list_areas())
    ids = {a.id for a in area_list}
    sub_by_ha = {e["ha_area_id"]: (sid, e) for sid, e in store.sub_areas.items() if e.get("ha_area_id")}
    # Unterbereiche sind im Label-Modus Labels in HA
    label_mode = store.settings["subarea_mode"] == SUBAREA_LABEL
    result = []
    for area in area_list:
        sub = sub_by_ha.get(area.id)
        is_sub = sub is not None and sub[1]["parent_id"] in ids
        result.append(
            {
                "id": area.id,
                "name": area.name,
                "icon": area.icon,
                "floor_id": area.floor_id,
                "parent_id": sub[1]["parent_id"] if is_sub else None,
                "short_name": sub[1]["name"] if is_sub else None,
                "color": sub[1].get("color") if is_sub else None,
                "virtual": False,
                **_label_look(label_mode and is_sub, sub_area_label_color(store, sub[1]) if is_sub else None),
            }
        )
    for sid, entry in store.sub_areas.items():
        if entry.get("ha_area_id") or entry["parent_id"] not in ids:
            continue
        parent = areas.async_get_area(entry["parent_id"])
        result.append(
            {
                "id": sid,
                "name": sub_area_name(parent.name, entry["name"]),
                "icon": entry.get("icon"),
                "floor_id": parent.floor_id,
                "parent_id": entry["parent_id"],
                "short_name": entry["name"],
                "color": entry.get("color"),
                "virtual": True,
                # Label in HA (nur im Label-Modus) – Ziel des Links auf der Geräteseite
                "label_id": (store.managed_labels.get(f"sub:{sid}") or {}).get("label_id"),
                **_label_look(label_mode, sub_area_label_color(store, entry)),
            }
        )
    return result


def _floors(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Etagen für die Auswahl im Bereich-Dialog (in HA-Reihenfolge: nach Ebene)."""
    floors = sorted(
        fr.async_get(hass).async_list_floors(),
        key=lambda f: (f.level if f.level is not None else 0, f.name.casefold()),
    )
    return [{"id": f.floor_id, "name": f.name, "icon": f.icon} for f in floors]


# ---------------------------------------------------------------------- Labels, Personen


def _labels(hass: HomeAssistant, managed_ids: set[str]) -> list[dict[str, Any]]:
    """Normale Labels von HA (die vom Device Manager gepflegten nicht)."""
    return [
        {
            "id": label.label_id,
            "name": label.name,
            "icon": label.icon,
            "color": label.color,
            "description": label.description,
            **_label_look(True, label.color),
        }
        for label in lr.async_get(hass).async_list_labels()
        if label.label_id not in managed_ids
    ]


def _persons(hass: HomeAssistant, store: DeviceManagerStore) -> list[dict[str, Any]]:
    """Personen von HA, ergänzt um die bei uns gespeicherte Farbe und das Icon."""
    as_label = bool(store.settings.get("person_labels"))
    return [
        {
            **p,
            "color": store.person_colors.get(p["id"]),
            # eigenes Icon (bei uns gespeichert) vor dem Icon aus HA
            "icon": store.person_icons.get(p["id"]) or p["icon"],
            "own_icon": store.person_icons.get(p["id"]),
            **_label_look(as_label, person_label_color(store, p["id"])),
        }
        for p in get_persons(hass)
    ]
