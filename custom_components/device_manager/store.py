"""Datenhaltung für Device Manager.

Die Daten liegen als JSON-Datei unter <config>/.storage/device_manager.
Home Assistant stellt dafür die Klasse `Store` bereit: Sie liest und schreibt die
Datei asynchron und sicher (erst in eine Temp-Datei, dann umbenennen).

Aufbau der Datei (Feld "data"):
{
  "categories": [                     # Reihenfolge = Anzeige-Reihenfolge
    {"id": "devices", "name": "Geräte", "icon": "mdi:devices",
     "parent_id": null, "collapsed": false,
     "offer": {"areas": null, "labels": true, "persons": null}},
    ...
  ],
  "assignments": {"<device_id>": "<category_id>", ...},
  "person_assignments": {"<device_id>": "<person_id>", ...},   # HA-Personen
  # Label in HA, das eine Person spiegelt; created = von uns angelegt
  "person_labels": {"<person_id>": {"label_id": "...", "created": true}, ...},
  # Farbe je Person (HA-Farbname oder #rrggbb); wird aufs Personen-Label übertragen
  "person_colors": {"<person_id>": "light-blue", ...},
  # Icon je Person; wird aufs Personen-Label übertragen (sonst mdi:account)
  "person_icons": {"<person_id>": "mdi:face-woman", ...},
  # Unterbereiche: HA-Bereich → Hauptbereich und Kurzname („Bett links“).
  # In HA heißt der Bereich „<Hauptbereich> · <Kurzname>“.
  "sub_areas": {"<area_id>": {"parent_id": "<area_id>", "name": "Bett links"}, ...},
  "unassigned_collapsed": false
}

Kategorien bilden einen Baum: "parent_id" zeigt auf die übergeordnete
Kategorie (null = Hauptkategorie). Die Liste bleibt flach; die Reihenfolge
von Geschwistern (gleiche parent_id) ergibt sich aus ihrer Reihenfolge in der
Liste.

"offer" legt fest, ob die Geräte der Kategorie im Fenster „Geräte hinzufügen“
der Bereiche, Labels bzw. Personen angeboten werden (null = wie die
übergeordnete Kategorie). Fehlende Felder älterer Dateien werden beim Laden
mit Standardwerten ergänzt, eine Migration ist deshalb nicht nötig.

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
    OFFER_VIEWS,
    STORAGE_KEY,
    STORAGE_VERSION,
    UNASSIGNED_ID,
)

UNASSIGNED_NAME = "Nicht zugeordnet"

# Platzhalter für „Parameter nicht angegeben“, wo None schon eine Bedeutung hat
UNCHANGED: Any = object()


def _clean_offer(raw: Any, base: dict[str, bool | None] | None = None) -> dict[str, bool | None]:
    """„Geräte anbieten für …“ bereinigen: genau die Schlüssel aus OFFER_VIEWS,
    Werte True/False/None. `base` = bisherige Werte, die `raw` teilweise überschreibt."""
    offer = {view: None for view in OFFER_VIEWS} if base is None else dict(base)
    if isinstance(raw, dict):
        for view in OFFER_VIEWS:
            if view in raw:
                value = raw[view]
                offer[view] = None if value is None else bool(value)
    return offer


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
        # Gerät → Person (ID der HA-Person). HA selbst kennt diese Zuordnung nicht.
        self.person_assignments: dict[str, str] = {}
        self.person_labels: dict[str, dict[str, Any]] = {}
        self.person_colors: dict[str, str] = {}
        self.person_icons: dict[str, str] = {}
        self.sub_areas: dict[str, dict[str, str]] = {}
        self.unassigned_collapsed: bool = False

    # ------------------------------------------------------------------ Laden/Speichern

    async def async_load(self) -> None:
        """Datei lesen. Gibt es noch keine, werden die Standard-Kategorien angelegt."""
        data = await self._store.async_load()
        if data is None:
            self.categories = [
                {**category, "parent_id": None, "collapsed": False, "offer": _clean_offer(None)}
                for category in DEFAULT_CATEGORIES
            ]
            self.assignments = {}
            self.person_assignments = {}
            self.person_labels = {}
            self.person_colors = {}
            self.person_icons = {}
            self.sub_areas = {}
            self.unassigned_collapsed = False
            await self._async_save(fire_event=False)
            return

        self.categories = [
            {
                "id": str(c["id"]),
                "name": str(c.get("name", "")),
                "icon": str(c.get("icon") or DEFAULT_ICON),
                "parent_id": str(c["parent_id"]) if c.get("parent_id") else None,
                "collapsed": bool(c.get("collapsed", False)),
                "offer": _clean_offer(c.get("offer")),
            }
            for c in data.get("categories", [])
            if "id" in c
        ]
        self._repair_tree()
        self.assignments = {
            str(k): str(v) for k, v in data.get("assignments", {}).items()
        }
        # Fehlt in älteren Dateien → leer (keine Migration nötig)
        self.person_assignments = {
            str(k): str(v) for k, v in data.get("person_assignments", {}).items()
        }
        self.person_labels = {
            str(k): {"label_id": str(v["label_id"]), "created": bool(v.get("created", False))}
            for k, v in data.get("person_labels", {}).items()
            if isinstance(v, dict) and v.get("label_id")
        }
        self.person_colors = {
            str(k): str(v) for k, v in data.get("person_colors", {}).items() if v
        }
        self.person_icons = {
            str(k): str(v) for k, v in data.get("person_icons", {}).items() if v
        }
        self.sub_areas = {
            str(k): {"parent_id": str(v["parent_id"]), "name": str(v.get("name", ""))}
            for k, v in data.get("sub_areas", {}).items()
            if isinstance(v, dict) and v.get("parent_id")
        }
        self.unassigned_collapsed = bool(data.get("unassigned_collapsed", False))

    def _repair_tree(self) -> None:
        """Kaputte Verweise reparieren (unbekannte Eltern, Kreise) → Hauptkategorie.

        Sollte nie vorkommen, schützt aber vor einer endlosen Baumanzeige, falls
        die Datei von Hand bearbeitet wurde.
        """
        by_id = {c["id"]: c for c in self.categories}
        for category in self.categories:
            seen = {category["id"]}
            parent_id = category["parent_id"]
            while parent_id is not None:
                parent = by_id.get(parent_id)
                if parent is None or parent_id in seen:
                    category["parent_id"] = None
                    break
                seen.add(parent_id)
                parent_id = parent["parent_id"]

    async def async_save(self, fire_event: bool = True) -> None:
        """Speichern von außen (ha_sync.py ändert person_labels/sub_areas direkt)."""
        await self._async_save(fire_event)

    async def _async_save(self, fire_event: bool = True) -> None:
        await self._store.async_save(
            {
                "categories": self.categories,
                "assignments": self.assignments,
                "person_assignments": self.person_assignments,
                "person_labels": self.person_labels,
                "person_colors": self.person_colors,
                "person_icons": self.person_icons,
                "sub_areas": self.sub_areas,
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

    def _clean_name(
        self, name: str, parent_id: str | None, ignore_id: str | None = None
    ) -> str:
        """Name prüfen. Eindeutig muss er nur unter Geschwistern sein, d. h.
        „Licht“ darf es unter „Küche“ und unter „Wohnzimmer“ geben."""
        name = (name or "").strip()[:MAX_NAME_LENGTH]
        if not name:
            raise StoreError("invalid_name", "Der Name darf nicht leer sein.")
        lowered = name.casefold()
        if (parent_id is None and lowered == UNASSIGNED_NAME.casefold()) or any(
            c["name"].casefold() == lowered
            and c["parent_id"] == parent_id
            and c["id"] != ignore_id
            for c in self.categories
        ):
            raise StoreError(
                "duplicate_name",
                f"Eine Kategorie „{name}“ gibt es auf dieser Ebene bereits.",
            )
        return name

    def _check_parent(self, category_id: str | None, parent_id: str | None) -> None:
        """Prüfen, ob parent_id als Elternteil taugt: existiert und ist weder die
        Kategorie selbst noch eine ihrer Unterkategorien (sonst entstünde ein Kreis)."""
        if parent_id is None:
            return
        node: str | None = parent_id
        while node is not None:
            if node == category_id:
                raise StoreError(
                    "invalid_parent",
                    "Eine Kategorie kann nicht in sich selbst oder eine ihrer "
                    "Unterkategorien verschoben werden.",
                )
            node = self._get(node)["parent_id"]

    def _insert(self, category: dict[str, Any], index: int | None) -> None:
        """Kategorie an Position `index` unter ihren Geschwistern einfügen
        (None oder zu groß = ans Ende)."""
        siblings = [
            c for c in self.categories if c["parent_id"] == category["parent_id"]
        ]
        if index is not None and 0 <= index < len(siblings):
            self.categories.insert(self.categories.index(siblings[index]), category)
        else:
            self.categories.append(category)

    def category_of(self, device_id: str) -> str | None:
        """Kategorie-ID eines Geräts oder None (= „Nicht zugeordnet“)."""
        return self.assignments.get(device_id)

    def person_of(self, device_id: str) -> str | None:
        """Personen-ID eines Geräts oder None (= „Ohne Person“)."""
        return self.person_assignments.get(device_id)

    async def async_cleanup(self, valid_device_ids: set[str]) -> None:
        """Zuordnungen entfernen, deren Gerät oder Kategorie nicht mehr existiert."""
        category_ids = {c["id"] for c in self.categories}
        stale = [
            device_id
            for device_id, category_id in self.assignments.items()
            if device_id not in valid_device_ids or category_id not in category_ids
        ]
        # Hier nur Personen-Zuordnungen gelöschter Geräte entfernen. Gelöschte
        # Personen räumt ha_sync.py auf (bei gemeldeter Löschung und beim
        # Start), weil die Personenliste aus HA kurz unvollständig sein kann.
        stale_persons = [
            device_id
            for device_id in self.person_assignments
            if device_id not in valid_device_ids
        ]
        if stale or stale_persons:
            for device_id in stale:
                del self.assignments[device_id]
            for device_id in stale_persons:
                del self.person_assignments[device_id]
            # Kein Event: Es ändert sich nichts, was das Panel anders anzeigen würde
            await self._async_save(fire_event=False)

    # ------------------------------------------------------------------ Kategorien

    async def async_create_category(
        self,
        name: str,
        icon: str | None,
        parent_id: str | None = None,
        offer: dict[str, bool | None] | None = None,
    ) -> dict[str, Any]:
        """Neue Kategorie anlegen, als letztes Kind von parent_id (None = Hauptkategorie)."""
        self._check_parent(None, parent_id)
        category = {
            "id": uuid.uuid4().hex,
            "name": self._clean_name(name, parent_id),
            "icon": icon or DEFAULT_ICON,
            "parent_id": parent_id,
            "collapsed": False,
            "offer": _clean_offer(offer),
        }
        self.categories.append(category)
        if parent_id is not None:
            # Elternteil aufklappen, damit man die neue Unterkategorie gleich sieht
            self._get(parent_id)["collapsed"] = False
        await self._async_save()
        return category

    async def async_update_category(
        self,
        category_id: str,
        name: str | None = None,
        icon: str | None = None,
        parent_id: str | None | object = UNCHANGED,
        offer: dict[str, bool | None] | None = None,
    ) -> dict[str, Any]:
        """Name, Icon, Elternteil und/oder „Geräte anbieten für …“ ändern.

        None = unverändert, "" beim Icon = Standard-Icon. `offer` darf auch nur
        einzelne Ansichten enthalten, die übrigen bleiben. Beim Elternteil steht
        None für „Hauptkategorie“, deshalb gibt es dort den Platzhalter UNCHANGED.
        Wechselt der Elternteil, kommt die Kategorie ans Ende der neuen Ebene.
        """
        category = self._get(category_id)
        new_parent = category["parent_id"] if parent_id is UNCHANGED else parent_id
        self._check_parent(category_id, new_parent)
        if name is not None or new_parent != category["parent_id"]:
            category["name"] = self._clean_name(
                category["name"] if name is None else name,
                new_parent,
                ignore_id=category_id,
            )
        if icon is not None:
            category["icon"] = icon or DEFAULT_ICON
        if offer is not None:
            category["offer"] = _clean_offer(offer, category["offer"])
        if new_parent != category["parent_id"]:
            self.categories.remove(category)
            category["parent_id"] = new_parent
            self._insert(category, None)
        await self._async_save()
        return category

    async def async_delete_category(self, category_id: str) -> None:
        """Kategorie löschen.

        Ihre Geräte fallen nach „Nicht zugeordnet“. Ihre Unterkategorien rücken
        eine Ebene nach oben, an die Stelle der gelöschten Kategorie.
        """
        category = self._get(category_id)
        parent_id = category["parent_id"]
        children = [c for c in self.categories if c["parent_id"] == category_id]
        for child in children:
            # Gleichnamige Geschwister auf der neuen Ebene vermeiden
            self._clean_name_on_move(child, parent_id, ignore_id=category_id)
            child["parent_id"] = parent_id
        for child in children:
            self.categories.remove(child)
        position = self.categories.index(category)
        self.categories.remove(category)
        self.categories[position:position] = children
        self.assignments = {
            device_id: cid
            for device_id, cid in self.assignments.items()
            if cid != category_id
        }
        await self._async_save()

    def _clean_name_on_move(
        self, category: dict[str, Any], parent_id: str | None, ignore_id: str
    ) -> None:
        """Beim Hochrücken: Gibt es den Namen auf der Zielebene schon, eine
        Nummer anhängen („Licht (2)“) statt das Löschen abzulehnen."""
        taken = {
            c["name"].casefold()
            for c in self.categories
            if c["parent_id"] == parent_id
            and c["id"] not in (category["id"], ignore_id)
        }
        if parent_id is None:
            taken.add(UNASSIGNED_NAME.casefold())
        base = category["name"]
        name, number = base, 2
        while name.casefold() in taken:
            suffix = f" ({number})"
            name = base[: MAX_NAME_LENGTH - len(suffix)] + suffix
            number += 1
        category["name"] = name

    async def async_move_category(
        self, category_id: str, parent_id: str | None, index: int | None
    ) -> None:
        """Kategorie verschieben (Drag & Drop): neuer Elternteil und Position
        unter den neuen Geschwistern (0 = ganz oben, None = ans Ende)."""
        category = self._get(category_id)
        self._check_parent(category_id, parent_id)
        if parent_id != category["parent_id"]:
            self._clean_name(category["name"], parent_id, ignore_id=category_id)
        self.categories.remove(category)
        category["parent_id"] = parent_id
        self._insert(category, index)
        if parent_id is not None:
            self._get(parent_id)["collapsed"] = False
        await self._async_save()

    async def async_set_collapsed(self, category_id: str, collapsed: bool) -> None:
        if category_id == UNASSIGNED_ID:
            self.unassigned_collapsed = collapsed
        else:
            self._get(category_id)["collapsed"] = collapsed
        await self._async_save()

    async def async_set_all_collapsed(self, collapsed: bool) -> None:
        """Alle Kategorien (und „Nicht zugeordnet“) auf einmal auf-/zuklappen."""
        for category in self.categories:
            category["collapsed"] = collapsed
        self.unassigned_collapsed = collapsed
        await self._async_save()

    # ------------------------------------------------------------------ Geräte

    async def async_assign_devices(self, device_ids: list[str], category_id: str | None) -> None:
        """Geräte einer Kategorie zuordnen (einmal speichern, ein Event).

        None oder "unassigned" = Zuordnung entfernen.
        """
        if category_id is not None and category_id != UNASSIGNED_ID:
            self._get(category_id)  # prüft, ob es die Kategorie gibt
        for device_id in device_ids:
            if category_id is None or category_id == UNASSIGNED_ID:
                self.assignments.pop(device_id, None)
            else:
                self.assignments[device_id] = category_id
        await self._async_save()

    async def async_set_person_style(
        self, person_id: str, color: str | None | object = UNCHANGED, icon: str | None | object = UNCHANGED
    ) -> None:
        """Farbe und/oder Icon einer Person setzen. None/"" = keins, UNCHANGED = nicht ändern."""
        for value, target in ((color, self.person_colors), (icon, self.person_icons)):
            if value is UNCHANGED:
                continue
            if value:
                target[person_id] = value
            else:
                target.pop(person_id, None)
        await self._async_save()

    async def async_assign_person(self, device_ids: list[str], person_id: str | None) -> None:
        """Geräte einer Person zuordnen (vorerst höchstens eine Person je Gerät).

        Mehrere Geräte auf einmal = einmal speichern, ein Event. None oder
        "unassigned" = Zuordnung entfernen. Ob es die Person gibt, prüft die
        API (die Personen gehören zu HA, nicht zu diesem Store).
        """
        for device_id in device_ids:
            if person_id is None or person_id == UNASSIGNED_ID:
                self.person_assignments.pop(device_id, None)
            else:
                self.person_assignments[device_id] = person_id
        await self._async_save()
