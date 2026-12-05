"""Bestandsaufnahme der Integration „Device Tools“ (nur lesen).

Device Tools (EuleMitKeule/device-tools) legt je Änderung einen Config Entry an:

  data["modification_type"]           "device" | "entity" | "merge"
  data["modification_entry_id"]       Ziel: Geräte-ID bzw. entity_id
                                      (bei selbst angelegten Geräten eine UUID)
  data["modification_entry_name"]     Name des Ziels beim Anlegen
  data["modification_is_custom_entry"] True = Gerät wurde von Device Tools angelegt
  data["modification_original_data"]  nur bei "merge": {Quellgerät: {"entities": {entity_id: {}}}}
  options["modification_data"]        Sollwerte, z. B. {"manufacturer": "…",
                                      "assigned_entities": [...]} bzw.
                                      {"device_id": "…", "entity_category": "config"}

Sonderwerte: entity_category "default" und entry_type "none" bedeuten „leer“.

Die Originalwerte (vor der Änderung) liegen in .storage/device_tools.original_data:
  {"entities": {entity_id: {attr: wert}}, "devices": {device_id: {attr: wert}}}
Fehlt ein Attribut dort, steuert Device Tools es nicht; dann ist der aktuelle
Wert aus der Registry das Original.

Hier wird nichts in HA geschrieben. async_device_tools_inventory() liefert die
Übersicht, build_import() macht daraus die Sollwerte für den eigenen Speicher.
"""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.loader import IntegrationNotFound, async_get_integration
from homeassistant.util import dt as dt_util
from homeassistant.util.json import load_json

_LOGGER = logging.getLogger(__name__)

DT_DOMAIN = "device_tools"
DT_STORE_KEY = "device_tools.original_data"

DEVICE_ATTRIBUTES = (
    "manufacturer",
    "model",
    "model_id",
    "sw_version",
    "hw_version",
    "serial_number",
    "via_device_id",
    "configuration_url",
    "entry_type",
)
ENTITY_ATTRIBUTES = ("device_id", "entity_category")

# Sollwerte, die „leer“ bedeuten
_EMPTY_SENTINELS = {("entity_category", "default"), ("entry_type", "none")}


async def async_dt_installed(hass: HomeAssistant) -> bool:
    """Ist Device Tools installiert (Dateien vorhanden), egal ob geladen?"""
    if DT_DOMAIN in hass.config.components:
        return True
    try:
        await async_get_integration(hass, DT_DOMAIN)
    except IntegrationNotFound:
        return False
    return True


def _plain(value: Any) -> Any:
    """Enum-Werte (EntityCategory, DeviceEntryType) als Text, sonst unverändert."""
    return getattr(value, "value", value)


def _desired(key: str, value: Any) -> Any:
    return None if (key, value) in _EMPTY_SENTINELS else value


async def _async_load_originals(hass: HomeAssistant) -> dict[str, dict[str, dict[str, Any]]]:
    """Originalwerte aus dem Speicher von Device Tools (leer, wenn nicht vorhanden)."""
    # Datei direkt lesen statt über Store(): Store würde bei abweichender
    # Version eine Migration verlangen, die wir für ein fremdes Format nicht haben.
    path = hass.config.path(".storage", DT_STORE_KEY)
    try:
        raw = await hass.async_add_executor_job(load_json, path, None)
    except Exception:  # noqa: BLE001 – fremdes Format: lieber leer als Absturz
        _LOGGER.warning("Originalwerte von Device Tools konnten nicht gelesen werden", exc_info=True)
        raw = None
    data = raw.get("data") if isinstance(raw, dict) else None
    data = data if isinstance(data, dict) else {}
    return {
        "devices": data.get("devices") or {},
        "entities": data.get("entities") or {},
    }


async def async_device_tools_inventory(hass: HomeAssistant) -> dict[str, Any]:
    """Alle Änderungen von Device Tools mit Soll-, Ist- und Originalwerten."""
    entries = hass.config_entries.async_entries(DT_DOMAIN)
    devices = dr.async_get(hass)
    entities = er.async_get(hass)
    originals = await _async_load_originals(hass)

    # Namen aller erwähnten Geräte/Entitäten sammeln (Anzeige im Panel)
    device_info: dict[str, dict[str, Any]] = {}
    entity_info: dict[str, dict[str, Any]] = {}

    def note_device(device_id: Any) -> None:
        if not isinstance(device_id, str) or device_id in device_info:
            return
        device = devices.async_get(device_id)
        device_info[device_id] = (
            {
                "name": device.name_by_user or device.name or "(ohne Namen)",
                "exists": True,
            }
            if device
            else {"name": None, "exists": False}
        )

    def note_entity(entity_id: str) -> er.RegistryEntry | None:
        entry = entities.async_get(entity_id)
        if entity_id not in entity_info:
            entity_info[entity_id] = (
                {
                    "name": entry.name or entry.original_name,
                    "device_id": entry.device_id,
                    "exists": True,
                }
                if entry
                else {"name": None, "device_id": None, "exists": False}
            )
            if entry:
                note_device(entry.device_id)
        return entry

    def entity_change(
        entity_id: str, key: str, desired: Any, original_known: bool = True
    ) -> dict[str, Any]:
        """Eine Entitäts-Eigenschaft: Soll / Ist / Original.

        original_known=False: Device Tools 1.x hält die Originale nur im
        Speicher – dann ist das Original hier nicht bekannt.
        """
        entry = note_entity(entity_id)
        current = _plain(getattr(entry, key, None)) if entry else None
        stored = originals["entities"].get(entity_id, {})
        original = stored[key] if key in stored else (current if original_known else None)
        if key == "device_id":
            note_device(desired)
            note_device(current)
            note_device(original)
        return {
            "attr": key,
            "desired": desired,
            "current": current,
            "original": original,
            "original_known": original_known or key in stored,
            "applied": current == desired,
        }

    def device_change(
        device_id: str, key: str, desired: Any, original_known: bool = True
    ) -> dict[str, Any]:
        """Eine Geräte-Eigenschaft: Soll / Ist / Original."""
        device = devices.async_get(device_id)
        current = _plain(getattr(device, key, None)) if device else None
        stored = originals["devices"].get(device_id, {})
        original = stored[key] if key in stored else (current if original_known else None)
        if key == "via_device_id":
            note_device(desired)
            note_device(current)
            note_device(original)
        return {
            "attr": key,
            "desired": desired,
            "current": current,
            "original": original,
            "original_known": original_known or key in stored,
            "applied": current == desired,
        }

    def _read_legacy(item: dict[str, Any], entry_id: str, mod: dict[str, Any]) -> None:
        """Device Tools 1.x: ein Eintrag je Gerät, alles in data["device_modification"].

          modification_name       Titel des Eintrags
          device_id / device_name Zielgerät (None bis zur ersten Ausführung)
          attribute_modification  {manufacturer, model, sw_version, hw_version,
                                   serial_number, via_device_id} – beim Anlegen mit
                                   den damaligen Werten vorbelegt, also alle sechs
          entity_modification     {"entities": [Registry-IDs]} – Entitäten am Gerät
          merge_modification      {"devices": [Geräte-IDs]} – deren Entitäten
                                   kommen auf das Zielgerät
        Originalwerte hält 1.x nur im Arbeitsspeicher; hier also unbekannt.
        """
        item["type"] = "device"
        item["legacy"] = True
        item["target_name"] = mod.get("device_name") or mod.get("modification_name")
        device_id = mod.get("device_id")
        device = devices.async_get(device_id) if isinstance(device_id, str) else None
        if device is None:
            # Selbst angelegtes Gerät, dessen ID noch nicht eingetragen ist
            device = devices.async_get_device(identifiers={(DT_DOMAIN, entry_id)})
        if device is not None:
            device_id = device.id
            item["custom_device"] = any(ident[0] == DT_DOMAIN for ident in device.identifiers)
        item["target_id"] = device_id if isinstance(device_id, str) else None
        note_device(item["target_id"])

        attrs = mod.get("attribute_modification") or {}
        if item["target_id"] and isinstance(attrs, dict):
            for key in DEVICE_ATTRIBUTES:
                if key in attrs:
                    item["changes"].append(
                        device_change(item["target_id"], key, attrs[key] or None, original_known=False)
                    )

        ents = (mod.get("entity_modification") or {}).get("entities") or []
        for registry_id in dict.fromkeys(ents):
            # 1.x speichert die interne Registry-ID; async_get kennt beide Formen
            reg = entities.async_get(registry_id)
            entity_id = reg.entity_id if reg else registry_id
            item["entities"].append(
                {
                    "entity_id": entity_id,
                    **entity_change(entity_id, "device_id", item["target_id"], original_known=False),
                }
            )

        for source_id in dict.fromkeys((mod.get("merge_modification") or {}).get("devices") or []):
            note_device(source_id)
            # Welche Entitäten von dort kamen, merkt sich 1.x nur im Speicher
            item["sources"].append({"device_id": source_id, "entity_ids": None})

    result: list[dict[str, Any]] = []
    for entry in entries:
        data = entry.data or {}
        mod_type = data.get("modification_type")
        target_id = data.get("modification_entry_id")
        mod_data = dict((entry.options or {}).get("modification_data") or {})
        item: dict[str, Any] = {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "type": mod_type,
            "legacy": False,
            "target_id": target_id,
            "target_name": data.get("modification_entry_name"),
            "custom_device": bool(data.get("modification_is_custom_entry")),
            "state": _plain(entry.state),
            "disabled": entry.disabled_by is not None,
            "changes": [],  # Eigenschaften des Ziels
            "entities": [],  # zugeordnete / zusammengeführte Entitäten
            "sources": [],  # merge: Quellgeräte
        }

        legacy = data.get("device_modification") or (entry.options or {}).get("device_modification")
        if mod_type is None and isinstance(legacy, dict):
            _read_legacy(item, entry.entry_id, legacy)

        elif mod_type == "device":
            if item["custom_device"]:
                # Selbst angelegtes Gerät: Kennung ist (device_tools, entry_id)
                device = devices.async_get_device(identifiers={(DT_DOMAIN, entry.entry_id)})
                if device is None and target_id:
                    device = devices.async_get_device(identifiers={(DT_DOMAIN, target_id)})
                item["target_id"] = device.id if device else None
            device_id = item["target_id"]
            note_device(device_id)
            for key in DEVICE_ATTRIBUTES:
                if key in mod_data and device_id:
                    item["changes"].append(device_change(device_id, key, _desired(key, mod_data[key])))
            for entity_id in dict.fromkeys(mod_data.get("assigned_entities") or []):
                item["entities"].append(
                    {"entity_id": entity_id, **entity_change(entity_id, "device_id", device_id)}
                )

        elif mod_type == "entity":
            note_entity(target_id)
            for key in ENTITY_ATTRIBUTES:
                if key in mod_data:
                    item["changes"].append(entity_change(target_id, key, _desired(key, mod_data[key])))

        elif mod_type == "merge":
            note_device(target_id)
            sources = data.get("modification_original_data") or {}
            for source_id, source_data in sources.items():
                note_device(source_id)
                entity_ids = list((source_data or {}).get("entities") or {})
                item["sources"].append({"device_id": source_id, "entity_ids": entity_ids})
                for entity_id in entity_ids:
                    item["entities"].append(
                        {
                            "entity_id": entity_id,
                            "source_device_id": source_id,
                            **entity_change(entity_id, "device_id", target_id),
                        }
                    )

        result.append(item)

    # Reihenfolge wie die Vorrangregel von Device Tools: Gerät, Zusammenführen, Entität
    order = {"device": 0, "merge": 1, "entity": 2}
    result.sort(key=lambda i: (order.get(i["type"], 9), (i["title"] or "").casefold()))

    return {
        "installed": await async_dt_installed(hass) or bool(entries),
        "loaded": DT_DOMAIN in hass.config.components,
        "entries": result,
        "devices": device_info,
        "entities": entity_info,
    }


def build_import(hass: HomeAssistant, inventory: dict[str, Any]) -> dict[str, Any]:
    """Aus der Bestandsaufnahme die Sollwerte für den eigenen Speicher bauen.

    Vorrang wie bei Device Tools: Gerät < Zusammenführen < Entität. Die Einträge
    der Bestandsaufnahme sind schon so sortiert, spätere überschreiben frühere.
    Originalwerte werden hier nicht übernommen – die stehen erst nach dem
    Entfernen von Device Tools fest.
    Liefert {"devices", "entities", "imported", "skipped"} (skipped = Texte).
    """
    entities_reg = er.async_get(hass)
    now = dt_util.utcnow().isoformat()
    devices: dict[str, dict[str, Any]] = {}
    entities: dict[str, dict[str, Any]] = {}
    imported: dict[str, dict[str, Any]] = {}
    skipped: list[str] = []

    def device_slot(device_id: str, item: dict[str, Any]) -> dict[str, Any]:
        info = inventory["devices"].get(device_id) or {}
        return devices.setdefault(
            device_id,
            {
                "name": info.get("name") or item.get("target_name"),
                "custom": bool(item.get("custom_device")),
                "attrs": {},
                "merge_from": [],
                "source": f"{DT_DOMAIN}:{item['entry_id']}",
            },
        )

    def entity_slot(entity_id: str, item: dict[str, Any]) -> dict[str, Any] | None:
        reg = entities_reg.async_get(entity_id)
        if reg is None:
            skipped.append(f"{item['title']}: Entität {entity_id} gibt es nicht mehr")
            return None
        slot = entities.setdefault(reg.id, {"entity_id": reg.entity_id})
        slot["source"] = f"{DT_DOMAIN}:{item['entry_id']}"
        return slot

    for item in inventory["entries"]:
        target = item.get("target_id")
        if item["type"] in ("device", "merge"):
            if not target:
                skipped.append(f"{item['title']}: Zielgerät nicht gefunden")
                continue
            slot = device_slot(target, item)
            for change in item["changes"]:
                slot["attrs"][change["attr"]] = change["desired"]
            for source in item["sources"]:
                if source["device_id"] not in slot["merge_from"] and source["device_id"] != target:
                    slot["merge_from"].append(source["device_id"])
            # Beim Zusammenführen gilt das ganze Quellgerät (auch künftige
            # Entitäten) – die einzelnen Entitäten nicht extra speichern.
            if item["type"] == "device":
                for row in item["entities"]:
                    if (eslot := entity_slot(row["entity_id"], item)) is not None:
                        eslot["device_id"] = target
        elif item["type"] == "entity":
            if (eslot := entity_slot(target, item)) is None:
                continue
            for change in item["changes"]:
                eslot[change["attr"]] = change["desired"]
        else:
            skipped.append(f"{item['title']}: unbekannter Typ")
            continue
        imported[item["entry_id"]] = {"title": item["title"], "at": now}

    return {"devices": devices, "entities": entities, "imported": imported, "skipped": skipped}
