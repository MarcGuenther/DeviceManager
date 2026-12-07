"""Kleine Hilfen, die mehrere Module brauchen (Geräte, Registry-Werte)."""

from __future__ import annotations

import uuid
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .const import DOMAIN
from .store import StoreError

# Anzeige, wenn ein Gerät weder eigenen Namen noch Namen der Integration hat
NO_NAME = "(ohne Namen)"


def plain_value(value: Any) -> Any:
    """Enum-Werte (EntityCategory, DeviceEntryType, …) als Text, sonst unverändert."""
    return getattr(value, "value", value)


def device_name(device: dr.DeviceEntry | None) -> str | None:
    """Name eines Geräts wie in HA: vom Nutzer vergebener Name, sonst der der Integration."""
    if device is None:
        return None
    return device.name_by_user or device.name


def device_ref(device: dr.DeviceEntry | None) -> dict[str, Any]:
    """Gerät für Anzeige-Listen im Panel: {name, exists} (fehlt es, ist name None)."""
    if device is None:
        return {"name": None, "exists": False}
    return {"name": device_name(device) or NO_NAME, "exists": True}


def change_row(
    key: str, desired: Any, current: Any, stored: dict[str, Any], original_known: bool = True
) -> dict[str, Any]:
    """Eine gesteuerte Eigenschaft für die Anzeige: Soll / Ist / Original.

    stored: gemerkte Originalwerte des Ziels. Fehlt der Schlüssel dort und ist
    original_known True, gilt der Ist-Wert als Original; sonst ist es unbekannt.
    """
    if key in stored:
        original = stored[key]
    else:
        original = current if original_known else None
    return {
        "attr": key,
        "desired": desired,
        "current": current,
        "original": original,
        "original_known": original_known or key in stored,
        "applied": current == desired,
    }


def get_persons(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Personen von HA, gelesen über die person.*-Entitäten.

    Das Attribut "id" ist die feste ID der Person (bleibt bei Umbenennung).
    """
    persons = []
    for state in hass.states.async_all("person"):
        person_id = state.attributes.get("id") or state.entity_id
        persons.append(
            {
                "id": str(person_id),
                "name": state.attributes.get("friendly_name") or state.entity_id,
                "icon": state.attributes.get("icon"),
                "picture": state.attributes.get("entity_picture"),
            }
        )
    return persons


def require_devices(hass: HomeAssistant, device_ids: list[str]) -> list[dr.DeviceEntry]:
    """Geräte holen; Fehler, wenn eines davon nicht (mehr) existiert."""
    registry = dr.async_get(hass)
    devices = [registry.async_get(device_id) for device_id in device_ids]
    if any(device is None for device in devices):
        text = "Das Gerät gibt es nicht mehr." if len(devices) == 1 else "Eines der Geräte gibt es nicht mehr."
        raise StoreError("not_found", text)
    return devices


def require_entities(hass: HomeAssistant, entity_ids: list[str]) -> list[er.RegistryEntry]:
    """Entitäten holen; Fehler, wenn eine davon nicht (mehr) existiert."""
    registry = er.async_get(hass)
    entries = [registry.async_get(entity_id) for entity_id in entity_ids]
    if any(entry is None for entry in entries):
        text = "Die Entität gibt es nicht mehr." if len(entries) == 1 else "Eine der Entitäten gibt es nicht mehr."
        raise StoreError("not_found", text)
    return entries


def is_own_device(device: dr.DeviceEntry) -> bool:
    """Vom Device Manager selbst angelegtes Gerät? Dessen Werte gehören uns –
    keine fremde Integration setzt sie zurück, also wird direkt geschrieben
    statt überschrieben."""
    return any(domain == DOMAIN for domain, *_ in device.identifiers)


def create_own_device(
    hass: HomeAssistant, name: str, manufacturer: str | None = None, model: str | None = None
) -> dr.DeviceEntry:
    """Neues eigenes Gerät in HA anlegen (Kennung (DOMAIN, zufällige ID), ohne Entitäten)."""
    entries = hass.config_entries.async_entries(DOMAIN)
    if not entries:
        raise StoreError("not_ready", "Device Manager ist nicht eingerichtet.")
    return dr.async_get(hass).async_get_or_create(
        config_entry_id=entries[0].entry_id,
        identifiers={(DOMAIN, uuid.uuid4().hex)},
        name=name,
        manufacturer=manufacturer,
        model=model,
    )
