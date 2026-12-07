"""Verwaltete Labels: Labels in HA, die der Device Manager selbst pflegt.

  person:<id>  Personen          (Einstellung „person_labels“)
  cat:<id>     Kategorien        (Einstellung „category_labels“ + Häkchen je
                                  Kategorie; die ganze Kette hängt am Gerät)
  sub:<id>     Unterbereiche     (nur im Label-Modus)

Ein verwaltetes Label gibt es nur, solange es mindestens ein Gerät trägt. Es
trägt eine kurze Beschreibung, z. B. „Device Manager: Personenlabel“, und
erscheint nicht in der Label-Ansicht des Panels. In store.managed_labels steht
je Schlüssel die Label-ID und ob wir das Label angelegt haben ("created") oder
ein vorhandenes übernommen haben (dann bleibt sein Name).

Das Aussehen (Farbe) berechnen nur die Funktionen hier – das Panel bekommt
das Ergebnis mitgeliefert (panel_data.py).
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import label_registry as lr

from .naming import assign_names, normalize, rename_two_phase
from .store import SUBAREA_LABEL, DeviceManagerStore
from .util import get_persons

_LOGGER = logging.getLogger(__name__)

PERSON_LABEL_ICON = "mdi:account"
SUB_LABEL_ICON = "mdi:texture-box"

# Beschreibungen unserer Labels beginnen immer damit; so erkennen wir eigenen
# Text und überschreiben nie eine Beschreibung des Nutzers.
DESC_MARK = "Device Manager:"


def _description(kind: str) -> str:
    """Kurzer Hinweistext, z. B. „Device Manager: Personenlabel“."""
    return f"{DESC_MARK} {kind}"


def _is_own_description(description: str | None) -> bool:
    return bool(description) and description.startswith(DESC_MARK)


def managed_label_ids(store: DeviceManagerStore) -> set[str]:
    """IDs aller Labels, die wir pflegen (in der Label-Ansicht ausgeblendet)."""
    return {e["label_id"] for e in store.managed_labels.values()}


# ---------------------------------------------------------------------- Aussehen


def person_label_color(store: DeviceManagerStore, person_id: str) -> str | None:
    """Labelfarbe einer Person (bei uns gespeichert)."""
    return store.person_colors.get(person_id)


def sub_area_label_color(store: DeviceManagerStore, entry: dict[str, Any]) -> str | None:
    """Labelfarbe eines Unterbereichs: eigene, sonst Standard aus den Einstellungen."""
    return entry.get("color") or store.settings.get("subarea_color")


def category_is_label(store: DeviceManagerStore, category_id: str) -> bool:
    """Wird die Kategorie gerade als Label in HA abgebildet?"""
    return bool(store.settings.get("category_labels")) and store.category_labeled(category_id)


# ---------------------------------------------------------------------- Abgleich


def _wanted(
    hass: HomeAssistant, store: DeviceManagerStore
) -> tuple[dict[str, dict[str, Any]], dict[str, set[str]]]:
    """Welche Labels sollen existieren und welches Gerät trägt welche?

    → ({Schlüssel: {base, color, icon, what}}, {device_id: {Schlüssel}})
    """
    settings = store.settings
    existing = {d.id for d in dr.async_get(hass).devices.values()}
    specs: dict[str, dict[str, Any]] = {}
    per_device: dict[str, set[str]] = {}

    if settings.get("person_labels"):
        persons = {p["id"]: p for p in get_persons(hass)}
        for device_id, person_id in store.person_assignments.items():
            if device_id not in existing or person_id not in persons:
                continue
            key = f"person:{person_id}"
            per_device.setdefault(device_id, set()).add(key)
            if key not in specs:
                specs[key] = {
                    "base": persons[person_id]["name"],
                    "color": person_label_color(store, person_id),
                    "icon": store.person_icons.get(person_id) or PERSON_LABEL_ICON,
                    "what": "Personenlabel",
                }

    if settings.get("category_labels"):
        for device_id, category_id in store.assignments.items():
            if device_id not in existing:
                continue
            for category in store.category_chain(category_id):  # ganze Kette
                if not store.category_labeled(category["id"]):
                    continue
                key = f"cat:{category['id']}"
                per_device.setdefault(device_id, set()).add(key)
                if key not in specs:
                    specs[key] = {
                        "base": category["name"],
                        "color": store.category_color(category["id"]),
                        "icon": category.get("icon"),
                        "what": "Kategorielabel",
                    }

    if settings["subarea_mode"] == SUBAREA_LABEL:
        for device_id, sid in store.sub_area_members.items():
            entry = store.sub_areas.get(sid)
            if device_id not in existing or entry is None:
                continue
            key = f"sub:{sid}"
            per_device.setdefault(device_id, set()).add(key)
            if key not in specs:
                specs[key] = {
                    "base": entry["name"],
                    "color": sub_area_label_color(store, entry),
                    "icon": entry.get("icon") or SUB_LABEL_ICON,
                    "what": "Unterbereichslabel",
                }
    return specs, per_device


def sync_managed_labels(hass: HomeAssistant, store: DeviceManagerStore) -> bool:
    """Verwaltete Labels anlegen, benennen, gestalten, aufräumen und an die
    Geräte hängen. True = Store geändert (Speichern macht der Aufrufer)."""
    labels = lr.async_get(hass)
    devices = dr.async_get(hass)
    specs, per_device = _wanted(hass, store)
    managed = store.managed_labels
    changed = False

    # 1) Nicht mehr gewollte Labels: von Geräten nehmen, eigene löschen
    for key in [k for k in managed if k not in specs]:
        entry = managed.pop(key)
        changed = True
        label_id = entry["label_id"]
        for device in list(devices.devices.values()):
            if label_id in device.labels:
                devices.async_update_device(device.id, labels=set(device.labels) - {label_id})
        existing = labels.async_get_label(label_id)
        if entry["created"] and existing is not None:
            labels.async_delete(label_id)
        elif existing is not None and _is_own_description(existing.description):
            labels.async_update(label_id, description=None)

    # Einträge, deren Label in HA gelöscht wurde, neu anlegen lassen
    for key in [k for k, e in managed.items() if labels.async_get_label(e["label_id"]) is None]:
        del managed[key]
        changed = True

    # 2) Namen vergeben: fremde Labels und übernommene (alte) blockieren
    own_ids = {e["label_id"] for e in managed.values() if e["created"]}
    reserved = {
        normalize(label.name) for label in labels.async_list_labels() if label.label_id not in own_ids
    }
    items = []
    for key, spec in specs.items():
        entry = managed.get(key)
        if entry and not entry["created"]:
            continue  # übernommenes Label behält seinen Namen
        current = labels.async_get_label(entry["label_id"]).name if entry else None
        items.append((key, spec["base"], current))
    names = assign_names(items, reserved)

    # 3) Bestehende umbenennen (zweistufig), neue anlegen
    rename_two_phase(
        {managed[k]["label_id"]: n for k, n in names.items() if k in managed},
        get_name=lambda lid: labels.async_get_label(lid).name,
        rename=lambda lid, name: labels.async_update(lid, name=name),
    )
    for key, name in names.items():
        if key in managed:
            continue
        spec = specs[key]
        try:
            label = labels.async_create(
                name,
                icon=spec["icon"] or None,
                color=spec["color"] or None,
                description=_description(spec["what"]),
            )
        except ValueError:
            _LOGGER.warning("Device Manager: Label „%s“ konnte nicht angelegt werden", name)
            continue
        managed[key] = {"label_id": label.label_id, "created": True}
        changed = True

    # 4) Farbe, Icon, Beschreibung angleichen
    for key, spec in specs.items():
        entry = managed.get(key)
        if entry is None:
            continue
        label = labels.async_get_label(entry["label_id"])
        created = entry["created"]
        kwargs: dict[str, Any] = {}
        if spec["color"] and label.color != spec["color"]:
            kwargs["color"] = spec["color"]
        elif not spec["color"] and created and label.color:
            kwargs["color"] = None
        if spec["icon"] and label.icon != spec["icon"]:
            kwargs["icon"] = spec["icon"]
        desc = _description(spec["what"])
        if label.description != desc and (
            created or not label.description or _is_own_description(label.description)
        ):
            kwargs["description"] = desc
        if kwargs:
            labels.async_update(label.label_id, **kwargs)

    # 5) Jedes Gerät trägt genau seine verwalteten Labels (andere bleiben)
    managed_ids = managed_label_ids(store)
    label_of = {k: e["label_id"] for k, e in managed.items()}
    for device in list(devices.devices.values()):
        wanted = {label_of[k] for k in per_device.get(device.id, ()) if k in label_of}
        current = set(device.labels)
        new = (current - managed_ids) | wanted
        if new != current:
            devices.async_update_device(device.id, labels=new)
    return changed
