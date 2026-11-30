"""Datenhaltung für Device Manager.

Die Daten liegen als JSON-Datei unter <config>/.storage/device_manager.
Home Assistant stellt dafür die Klasse `Store` bereit: Sie liest und schreibt die
Datei asynchron und sicher (erst in eine Temp-Datei, dann umbenennen).

Aufbau der Datei (Feld "data"):
{
  "categories": [                     # Reihenfolge = Anzeige-Reihenfolge
    {"id": "devices", "name": "Geräte", "icon": "mdi:devices", "collapsed": false},
    ...
  ],
  "assignments": {"<device_id>": "<category_id>", ...},
  "unassigned_collapsed": false
}

C#-Vergleich: Diese Klasse ist so etwas wie ein kleines Repository mit
In-Memory-Cache. Gelesen wird aus den Feldern, jede Änderung wird sofort
gespeichert.
"""

from __future__ import annotations

import uuid
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import (
    DEFAULT_CATEGORIES,
    DEFAULT_ICON,
    EVENT_UPDATED,
    MAX_NAME_LENGTH,
    STORAGE_KEY,
    STORAGE_VERSION,
    UNASSIGNED_ID,
)

UNASSIGNED_NAME = "Nicht zugeordnet"


class StoreError(Exception):
    """Fachlicher Fehler (z. B. Kategorie nicht gefunden). Wird ans Panel gemeldet."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class DeviceManagerStore:
    """Kategorien und Geräte-Zuordnungen."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.categories: list[dict[str, Any]] = []
        self.assignments: dict[str, str] = {}
        self.unassigned_collapsed: bool = False

    # ------------------------------------------------------------------ Laden/Speichern

    async def async_load(self) -> None:
        """Datei lesen. Gibt es noch keine, werden die Standard-Kategorien angelegt."""
        data = await self._store.async_load()
        if data is None:
            self.categories = [
                {**category, "collapsed": False} for category in DEFAULT_CATEGORIES
            ]
            self.assignments = {}
            self.unassigned_collapsed = False
            await self._async_save(fire_event=False)
            return

        self.categories = [
            {
                "id": str(c["id"]),
                "name": str(c.get("name", "")),
                "icon": str(c.get("icon") or DEFAULT_ICON),
                "collapsed": bool(c.get("collapsed", False)),
            }
            for c in data.get("categories", [])
            if "id" in c
        ]
        self.assignments = {
            str(k): str(v) for k, v in data.get("assignments", {}).items()
        }
        self.unassigned_collapsed = bool(data.get("unassigned_collapsed", False))

    async def _async_save(self, fire_event: bool = True) -> None:
        await self._store.async_save(
            {
                "categories": self.categories,
                "assignments": self.assignments,
                "unassigned_collapsed": self.unassigned_collapsed,
            }
        )
        if fire_event:
            # Alle offenen Panels laden daraufhin neu
            self._hass.bus.async_fire(EVENT_UPDATED)

    # ------------------------------------------------------------------ Hilfen

    def _get(self, category_id: str) -> dict[str, Any]:
        for category in self.categories:
            if category["id"] == category_id:
                return category
        raise StoreError("not_found", "Die Kategorie wurde nicht gefunden.")

    def _clean_name(self, name: str, ignore_id: str | None = None) -> str:
        name = (name or "").strip()[:MAX_NAME_LENGTH]
        if not name:
            raise StoreError("invalid_name", "Der Name darf nicht leer sein.")
        lowered = name.casefold()
        if lowered == UNASSIGNED_NAME.casefold() or any(
            c["name"].casefold() == lowered and c["id"] != ignore_id
            for c in self.categories
        ):
            raise StoreError(
                "duplicate_name", f"Eine Kategorie „{name}“ gibt es bereits."
            )
        return name

    def category_of(self, device_id: str) -> str | None:
        """Kategorie-ID eines Geräts oder None (= „Nicht zugeordnet“)."""
        return self.assignments.get(device_id)

    async def async_cleanup(self, valid_device_ids: set[str]) -> None:
        """Zuordnungen entfernen, deren Gerät oder Kategorie nicht mehr existiert."""
        category_ids = {c["id"] for c in self.categories}
        stale = [
            device_id
            for device_id, category_id in self.assignments.items()
            if device_id not in valid_device_ids or category_id not in category_ids
        ]
        if stale:
            for device_id in stale:
                del self.assignments[device_id]
            # Kein Event: Es ändert sich nichts, was das Panel anders anzeigen würde
            await self._async_save(fire_event=False)

    # ------------------------------------------------------------------ Kategorien

    async def async_create_category(self, name: str, icon: str | None) -> dict[str, Any]:
        category = {
            "id": uuid.uuid4().hex,
            "name": self._clean_name(name),
            "icon": icon or DEFAULT_ICON,
            "collapsed": False,
        }
        self.categories.append(category)
        await self._async_save()
        return category

    async def async_update_category(
        self, category_id: str, name: str | None = None, icon: str | None = None
    ) -> dict[str, Any]:
        """Name und/oder Icon ändern. None = unverändert, "" beim Icon = Standard-Icon."""
        category = self._get(category_id)
        if name is not None:
            category["name"] = self._clean_name(name, ignore_id=category_id)
        if icon is not None:
            category["icon"] = icon or DEFAULT_ICON
        await self._async_save()
        return category

    async def async_delete_category(self, category_id: str) -> None:
        """Kategorie löschen. Ihre Geräte fallen nach „Nicht zugeordnet“."""
        category = self._get(category_id)
        self.categories.remove(category)
        self.assignments = {
            device_id: cid
            for device_id, cid in self.assignments.items()
            if cid != category_id
        }
        await self._async_save()

    async def async_reorder_categories(self, order: list[str]) -> None:
        """Neue Reihenfolge setzen. Unbekannte IDs werden ignoriert, fehlende hinten angehängt."""
        by_id = {c["id"]: c for c in self.categories}
        new_list = [by_id.pop(cid) for cid in order if cid in by_id]
        new_list.extend(c for c in self.categories if c["id"] in by_id)
        self.categories = new_list
        await self._async_save()

    async def async_set_collapsed(self, category_id: str, collapsed: bool) -> None:
        if category_id == UNASSIGNED_ID:
            self.unassigned_collapsed = collapsed
        else:
            self._get(category_id)["collapsed"] = collapsed
        await self._async_save()

    # ------------------------------------------------------------------ Geräte

    async def async_assign_device(self, device_id: str, category_id: str | None) -> None:
        """Gerät einer Kategorie zuordnen. None oder "unassigned" = Zuordnung entfernen."""
        if category_id is None or category_id == UNASSIGNED_ID:
            self.assignments.pop(device_id, None)
        else:
            self._get(category_id)  # prüft, ob es die Kategorie gibt
            self.assignments[device_id] = category_id
        await self._async_save()
