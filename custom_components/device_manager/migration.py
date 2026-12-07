"""Import-Assistent „Device Tools“: Umstieg auf die eigene Mechanik (overrides.py).

Der Assistent im Panel fragt den Stand hier ab (async_wizard_status) und leitet
daraus die Schritte ab – es gibt keinen gespeicherten „aktuellen Schritt“:

  1. Backup                    (macht der Nutzer selbst)
  2. Daten übernehmen          overrides["imported"] gefüllt
  3. Eigene Geräte anlegen     keine von Device Tools angelegten Geräte mehr offen
  4. Device Tools entfernen    keine Config Entries von device_tools mehr
  5. HA neu starten            Start nach overrides["dt_removed_at"]
  6. Überschreiben einschalten overrides["active"]
  7. Prüfen / 8. Deinstallieren (HACS, macht der Nutzer selbst)

Warum eigene Geräte: Geräte, die Device Tools selbst angelegt hat, gehören
dessen Config Entry und verschwinden mit ihm. Der Device Manager legt deshalb
vorher eigene Geräte an (gleicher Name, Hersteller, Modell, Bereich, Labels,
Kategorie, Person) und biegt seine Sollwerte auf sie um. Danach sind es ganz
normale eigene Geräte. Die Geräte-ID ändert sich dabei; Automationen, Skripte
und Szenen mit der alten ID werden nur aufgelistet, nicht geändert.
overrides["replaced"] protokolliert nur, welche alte ID zu welchem neuen Gerät
wurde (für diese Liste).

Warum der Neustart: Device Tools 1.x kennt Originalwerte nur im Arbeitsspeicher.
Erst nach einem Neustart setzen alle Integrationen wieder ihre echten Werte –
und erst dann lässt sich zuverlässig erkennen, welche Sollwerte gar nichts
ändern (die fallen beim Einschalten weg).
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.util import dt as dt_util

from .const import BOOT_KEY
from .device_tools_import import (
    DT_DOMAIN,
    async_device_tools_inventory,
    async_dt_installed,
    build_import,
)
from .store import DeviceManagerStore, StoreError
from .util import create_own_device, device_name

_LOGGER = logging.getLogger(__name__)


def _parse(value: Any) -> datetime | None:
    return dt_util.parse_datetime(value) if isinstance(value, str) else None


def restart_pending(hass: HomeAssistant, store: DeviceManagerStore) -> bool:
    """True = Device Tools wurde entfernt, HA seitdem aber nicht neu gestartet."""
    removed = _parse(store.overrides.get("dt_removed_at"))
    boot = hass.data.get(BOOT_KEY)
    return removed is not None and boot is not None and boot <= removed


def _pending_custom(store: DeviceManagerStore) -> list[str]:
    """Von Device Tools angelegte Geräte, für die noch kein eigenes Gerät angelegt ist."""
    return [device_id for device_id, rec in store.overrides["devices"].items() if rec.get("custom")]


async def async_wizard_status(hass: HomeAssistant, store: DeviceManagerStore, engine: Any) -> dict[str, Any]:
    """Stand des Umstiegs für den Assistenten."""
    ov = store.overrides
    entries = hass.config_entries.async_entries(DT_DOMAIN)
    imported = bool(ov["imported"])

    # Einträge wurden außerhalb des Assistenten entfernt → Zeitpunkt jetzt merken,
    # damit der Neustart-Schritt greift
    if imported and not entries and not ov.get("dt_removed_at") and not ov["active"]:
        ov["dt_removed_at"] = dt_util.utcnow().isoformat()
        await store.async_save(fire_event=False)

    pending = _pending_custom(store)
    old_ids = pending + list(ov.get("replaced", {}))
    return {
        "installed": await async_dt_installed(hass),
        "loaded": DT_DOMAIN in hass.config.components,
        "entries": len(entries),
        "imported": imported,
        "imported_entries": len(ov["imported"]),
        "devices": len(ov["devices"]),
        "entities": len(ov["entities"]),
        "custom_pending": [_device_label(hass, store, d) for d in pending],
        "replaced": [
            {"old": old, "new": new, "name": _name_of(hass, new) or old}
            for old, new in (ov.get("replaced") or {}).items()
        ],
        "references": _references(hass, old_ids),
        "dt_removed_at": ov.get("dt_removed_at"),
        "restart_pending": restart_pending(hass, store),
        "active": ov["active"],
        "overrides": engine.status(),
    }


def _name_of(hass: HomeAssistant, device_id: str) -> str | None:
    """Name des Geräts mit dieser ID (None = gibt es nicht)."""
    return device_name(dr.async_get(hass).async_get(device_id))


def _device_label(hass: HomeAssistant, store: DeviceManagerStore, device_id: str) -> dict[str, Any]:
    rec = store.overrides["devices"].get(device_id) or {}
    return {
        "id": device_id,
        "name": _name_of(hass, device_id) or rec.get("name") or device_id,
        "exists": dr.async_get(hass).async_get(device_id) is not None,
    }


# ---------------------------------------------------------------------- Automationen usw.


def _references(hass: HomeAssistant, device_ids: list[str]) -> list[dict[str, Any]]:
    """Automationen, Skripte und Szenen, die eine dieser Geräte-IDs verwenden.

    Nutzt die Hilfsfunktionen der jeweiligen HA-Komponente (dieselben, die HA
    für „Zugehörige Elemente“ verwendet). Fehlt eine davon, wird sie übersprungen.
    """
    finders: list[tuple[str, Any]] = []
    try:
        from homeassistant.components import automation

        finders.append(("automation", automation.automations_with_device))
    except ImportError:  # pragma: no cover
        pass
    try:
        from homeassistant.components import script

        finders.append(("script", script.scripts_with_device))
    except ImportError:  # pragma: no cover
        pass
    try:
        from homeassistant.components.homeassistant import scene as ha_scene

        if hasattr(ha_scene, "scenes_with_device"):
            finders.append(("scene", ha_scene.scenes_with_device))
    except ImportError:  # pragma: no cover
        pass

    found: dict[str, dict[str, Any]] = {}
    for device_id in device_ids:
        for kind, finder in finders:
            try:
                entity_ids = finder(hass, device_id)
            except Exception:  # noqa: BLE001 – Komponente nicht geladen o. ä.
                continue
            for entity_id in entity_ids:
                item = found.setdefault(entity_id, _reference(hass, kind, entity_id))
                if device_id not in item["device_ids"]:
                    item["device_ids"].append(device_id)
    return sorted(found.values(), key=lambda r: (r["kind"], r["name"].casefold()))


def _reference(hass: HomeAssistant, kind: str, entity_id: str) -> dict[str, Any]:
    """Anzeigename und Link zum Bearbeiten in HA."""
    state = hass.states.get(entity_id)
    name = (state.attributes.get("friendly_name") if state else None) or entity_id
    config_id = state.attributes.get("id") if state else None
    if kind == "automation":
        path = f"/config/automation/edit/{config_id}" if config_id else None
    elif kind == "script":
        path = f"/config/script/edit/{entity_id.split('.', 1)[1]}"
    else:
        path = f"/config/scene/edit/{config_id}" if config_id else None
    return {"kind": kind, "entity_id": entity_id, "name": name, "path": path, "device_ids": []}


# ---------------------------------------------------------------------- Eigene Geräte anlegen


async def async_create_own_devices(
    hass: HomeAssistant, store: DeviceManagerStore, sync: Any
) -> list[dict[str, Any]]:
    """Für jedes von Device Tools angelegte Gerät ein eigenes Gerät anlegen.

    Übernommen werden Name, eigener Name, Hersteller, Modell, Bereich, Labels,
    „deaktiviert“ sowie Kategorie, Person und Label-Unterbereich des Device
    Managers. Die Sollwerte (Entitäten, Zusammenführungen, „Verbunden über“)
    zeigen danach auf das neue Gerät. Das alte bleibt bis zum Entfernen von
    Device Tools bestehen.
    """
    if store.overrides["active"]:
        raise StoreError("overrides_active", "Das Überschreiben ist schon aktiv.")
    dev_reg = dr.async_get(hass)
    ov = store.overrides
    created: list[dict[str, Any]] = []

    for old_id in _pending_custom(store):
        rec = ov["devices"][old_id]
        old = dev_reg.async_get(old_id)
        attrs = rec.get("attrs") or {}
        name = (old.name if old else None) or rec.get("name") or "Gerät"
        new = create_own_device(
            hass,
            name,
            manufacturer=attrs.get("manufacturer") or (old.manufacturer if old else None),
            model=attrs.get("model") or (old.model if old else None),
        )
        if old is not None:
            dev_reg.async_update_device(
                new.id,
                area_id=old.area_id,
                labels=set(old.labels),
                name_by_user=old.name_by_user,
                disabled_by=(
                    dr.DeviceEntryDisabler.USER
                    if old.disabled_by == dr.DeviceEntryDisabler.USER
                    else None
                ),
            )
        _remap(store, old_id, new.id)
        created.append({"old": old_id, "new": new.id, "name": name})

    if created:
        await store.async_save()
        # Kategorie-/Personen-Labels am neuen Gerät anbringen
        await sync.async_sync_all()
    return created


def _remap(store: DeviceManagerStore, old_id: str, new_id: str) -> None:
    """Alle Verweise im Store vom alten auf das neue Gerät umbiegen."""
    ov = store.overrides
    rec = ov["devices"].pop(old_id)
    # Neues Gerät = normales eigenes Gerät (kein besonderes Merkmal)
    ov["devices"][new_id] = {**rec, "custom": False}
    for item in ov["entities"].values():
        if item.get("device_id") == old_id:
            item["device_id"] = new_id
    for device in ov["devices"].values():
        sources = device.get("merge_from") or []
        device["merge_from"] = [new_id if s == old_id else s for s in sources]
        attrs = device.get("attrs") or {}
        if attrs.get("via_device_id") == old_id:
            attrs["via_device_id"] = new_id
    ov.setdefault("replaced", {})[old_id] = new_id
    # Zuordnungen des Device Managers kopieren (das alte Gerät verschwindet später)
    for mapping in (store.assignments, store.person_assignments, store.sub_area_members):
        if old_id in mapping:
            mapping[new_id] = mapping[old_id]


# ---------------------------------------------------------------------- Daten übernehmen, einschalten


async def async_inventory(hass: HomeAssistant, store: DeviceManagerStore, engine: Any) -> dict[str, Any]:
    """Bestandsaufnahme von Device Tools; je Eintrag zusätzlich "imported":
    wann er übernommen wurde (oder None), dazu der Stand der Mechanik."""
    inventory = await async_device_tools_inventory(hass)
    imported = store.overrides["imported"]
    for item in inventory["entries"]:
        item["imported"] = (imported.get(item["entry_id"]) or {}).get("at")
    inventory["overrides"] = engine.status()
    return inventory


async def async_import(hass: HomeAssistant, store: DeviceManagerStore) -> dict[str, Any]:
    """Sollwerte aller Device-Tools-Einträge in den eigenen Speicher übernehmen.

    In HA ändert sich dabei nichts. Erneutes Übernehmen ersetzt den vorigen
    Stand – deshalb nur, solange das Überschreiben noch aus ist.
    Liefert Anzahlen und die übersprungenen Einträge (Texte).
    """
    if store.overrides["active"]:
        raise StoreError(
            "overrides_active", "Das Überschreiben ist aktiv – Übernehmen ist nicht mehr möglich."
        )
    result = build_import(hass, await async_device_tools_inventory(hass))
    await store.async_import_overrides(result["devices"], result["entities"], result["imported"])
    return {
        "devices": len(result["devices"]),
        "entities": len(result["entities"]),
        "entries": len(result["imported"]),
        "skipped": result["skipped"],
    }


async def async_set_active(
    hass: HomeAssistant, store: DeviceManagerStore, engine: Any, active: bool
) -> None:
    """Überschreiben ein-/ausschalten. Ein geht erst nach dem Neustart, der auf
    das Entfernen von Device Tools folgt (und nur ohne Device-Tools-Einträge)."""
    if active and restart_pending(hass, store):
        raise StoreError(
            "restart_pending",
            "Erst Home Assistant neu starten – Device Tools wurde gerade entfernt, "
            "die echten Originalwerte stehen erst nach dem Neustart fest.",
        )
    await engine.async_set_active(active, len(hass.config_entries.async_entries(DT_DOMAIN)))


# ---------------------------------------------------------------------- Device Tools entfernen


async def async_remove_device_tools_entries(hass: HomeAssistant, store: DeviceManagerStore) -> int:
    """Alle Config Entries von Device Tools löschen (es nimmt seine Änderungen zurück)."""
    if not store.overrides["imported"]:
        raise StoreError("not_imported", "Erst die Daten von Device Tools übernehmen.")
    if _pending_custom(store):
        raise StoreError("own_devices_missing", "Erst die eigenen Geräte anlegen.")
    entries = hass.config_entries.async_entries(DT_DOMAIN)
    for entry in entries:
        await hass.config_entries.async_remove(entry.entry_id)
    store.overrides["dt_removed_at"] = dt_util.utcnow().isoformat()
    await store.async_save()
    _LOGGER.info("Device Manager: %d Einträge von Device Tools entfernt", len(entries))
    return len(entries)
