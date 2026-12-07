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
  # Farbe/Icon je Person; werden aufs Personen-Label übertragen
  "person_colors": {"<person_id>": "light-blue", ...},
  "person_icons": {"<person_id>": "mdi:face-woman", ...},
  # Freie Beschreibung je Gerät – nur hier gespeichert, nicht in HA
  "device_descriptions": {"<device_id>": "Steht im Keller …", ...},
  # Unterbereiche (eigene Objekte). Je nach Einstellung „subarea_mode“ sind
  # sie in HA ein eigener Bereich (ha_area_id) oder nur ein Label.
  "sub_areas": {"<sub_id>": {"parent_id": "<HA-Bereich>", "name": "Bett links",
                "icon": null, "color": null, "ha_area_id": "<HA-Bereich>|null"}, ...},
  # Nur im Label-Modus: Gerät → Unterbereich (in HA steht es im Hauptbereich)
  "sub_area_members": {"<device_id>": "<sub_id>", ...},
  # Alle Labels, die der Device Manager in HA pflegt. Schlüssel:
  # "person:<id>", "cat:<id>", "sub:<id>"; created = von uns angelegt
  "managed_labels": {"<key>": {"label_id": "...", "created": true}, ...},
  "settings": {...},                  # globale Einstellungen, siehe DEFAULT_SETTINGS
  "unassigned_collapsed": false,
  # Änderungen an Geräten/Entitäten in HA (Ersatz für „Device Tools“), siehe
  # EMPTY_OVERRIDES. Solange "active" false ist, wird nichts angewendet.
  "overrides": {...}
}

Ältere Dateien: "person_labels" wird nach "managed_labels" übernommen,
Unterbereiche ohne "ha_area_id" waren immer eigene HA-Bereiche (Schlüssel =
Bereichs-ID).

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

# Abbildungsarten der Unterbereiche in HA
SUBAREA_PREFIXED = "prefixed"  # eigener Bereich „Schlafzimmer · Bett links“
SUBAREA_OWN_NAME = "own_name"  # eigener Bereich „Bett links“
SUBAREA_LABEL = "label"  # Gerät im Hauptbereich + Label „Bett links“
SUBAREA_NONE = "none"  # Gerät im Hauptbereich, Unterbereich nur im Device Manager
SUBAREA_MODES = (SUBAREA_PREFIXED, SUBAREA_OWN_NAME, SUBAREA_LABEL, SUBAREA_NONE)
# Arten, bei denen ein Unterbereich in HA ein eigener Bereich ist
SUBAREA_AREA_MODES = (SUBAREA_PREFIXED, SUBAREA_OWN_NAME)

DEFAULT_SETTINGS: dict[str, Any] = {
    "subarea_mode": SUBAREA_PREFIXED,
    "subarea_color": None,  # Standard-Labelfarbe der Unterbereiche (Label-Modus)
    "person_labels": True,  # Personen als Labels in HA
    "category_labels": False,  # Kategorien als Labels in HA
    "category_color": None,  # Standard-Labelfarbe der Kategorien
    "show_counts": True,  # Anzahlen hinter Überschriften im Panel anzeigen
}


def empty_overrides() -> dict[str, Any]:
    """Leere Änderungsdaten (Geräte/Entitäten in HA überschreiben).

    {
      "active": false,          # Mechanik an/aus – erst nach dem Umstieg an
      "devices": {              # je Geräte-ID
        "<device_id>": {
          "name": "SONY …",     # Name zur Anzeige / zum Neuanlegen
          "custom": false,      # true = Gerät stammt von Device Tools und muss
                                #        beim Umstieg neu angelegt werden
          "attrs": {"manufacturer": "SONY", ...},   # Sollwerte
          "merge_from": ["<device_id>", ...],      # Entitäten dieser Geräte hierher
          "source": "device_tools:<entry_id>"
        }
      },
      "entities": {             # je Registry-ID der Entität (bleibt bei Umbenennung gleich)
        "<registry_id>": {
          "entity_id": "sensor.x",    # nur zur Anzeige
          "device_id": "<device_id>", # Soll-Gerät (fehlt = nicht ändern)
          "entity_category": null,    # nur wenn gesetzt: null/"config"/"diagnostic"
          "source": "device_tools:<entry_id>"
        }
      },
      "originals": {"devices": {}, "entities": {}},   # Originalwerte (ab Umstieg)
      "imported": {"<entry_id>": {"title": "...", "at": "<ISO-Zeit>"}},
      # Umstieg von Device Tools (Assistent) – nur Protokoll des Umstiegs:
      "replaced": {"<alte Geräte-ID>": "<neues eigenes Gerät>"},
      "dt_removed_at": "<ISO-Zeit>" | null   # Einträge von Device Tools entfernt
    }
    Beim Umstieg angelegte Geräte sind normale eigene Geräte; ihr Eintrag in
    devices unterscheidet sich durch nichts von anderen.
    """
    return {
        "active": False,
        "devices": {},
        "entities": {},
        "originals": {"devices": {}, "entities": {}},
        "imported": {},
        "replaced": {},
        "dt_removed_at": None,
    }


def _clean_overrides(raw: Any) -> dict[str, Any]:
    """Geladene Änderungsdaten auf die erwartete Form bringen."""
    result = empty_overrides()
    if not isinstance(raw, dict):
        return result
    result["active"] = bool(raw.get("active", False))
    for key in ("devices", "entities", "imported"):
        if isinstance(raw.get(key), dict):
            result[key] = {str(k): v for k, v in raw[key].items() if isinstance(v, dict)}
    originals = raw.get("originals")
    if isinstance(originals, dict):
        for key in ("devices", "entities"):
            if isinstance(originals.get(key), dict):
                result["originals"][key] = originals[key]
    if isinstance(raw.get("replaced"), dict):
        result["replaced"] = {str(k): str(v) for k, v in raw["replaced"].items() if v}
    if raw.get("dt_removed_at"):
        result["dt_removed_at"] = str(raw["dt_removed_at"])
    return result


def clean_settings(raw: Any, base: dict[str, Any] | None = None) -> dict[str, Any]:
    """Einstellungen bereinigen; `raw` darf nur einen Teil enthalten."""
    settings = dict(DEFAULT_SETTINGS if base is None else base)
    if isinstance(raw, dict):
        if raw.get("subarea_mode") in SUBAREA_MODES:
            settings["subarea_mode"] = raw["subarea_mode"]
        for key in ("subarea_color", "category_color"):
            if key in raw:
                settings[key] = str(raw[key]) if raw[key] else None
        for key in ("person_labels", "category_labels", "show_counts"):
            if key in raw:
                settings[key] = bool(raw[key])
    return settings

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


def clean_name(name: str | None) -> str:
    """Namen kürzen und auf leer prüfen (Kategorien, Bereiche, Labels)."""
    name = (name or "").strip()[:MAX_NAME_LENGTH]
    if not name:
        raise StoreError("invalid_name", "Der Name darf nicht leer sein.")
    return name


class DeviceManagerStore:
    """Kategorien und Geräte-Zuordnungen."""

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass
        self._store: Store[dict[str, Any]] = Store(hass, STORAGE_VERSION, STORAGE_KEY)
        self.categories: list[dict[str, Any]] = []
        self.assignments: dict[str, str] = {}
        # Gerät → Person (ID der HA-Person). HA selbst kennt diese Zuordnung nicht.
        self.person_assignments: dict[str, str] = {}
        self.person_colors: dict[str, str] = {}
        self.person_icons: dict[str, str] = {}
        self.device_descriptions: dict[str, str] = {}
        self.sub_areas: dict[str, dict[str, Any]] = {}
        self.sub_area_members: dict[str, str] = {}
        self.managed_labels: dict[str, dict[str, Any]] = {}
        self.settings: dict[str, Any] = dict(DEFAULT_SETTINGS)
        self.unassigned_collapsed: bool = False
        self.overrides: dict[str, Any] = empty_overrides()

    # ------------------------------------------------------------------ Laden/Speichern

    async def async_load(self) -> None:
        """Datei lesen. Gibt es noch keine, werden die Standard-Kategorien angelegt."""
        data = await self._store.async_load()
        if data is None:
            self.categories = [
                {
                    **category,
                    "parent_id": None,
                    "collapsed": False,
                    "offer": _clean_offer(None),
                    "ha_label": None,
                    "color": None,
                }
                for category in DEFAULT_CATEGORIES
            ]
            self.assignments = {}
            self.person_assignments = {}
            self.person_colors = {}
            self.person_icons = {}
            self.device_descriptions = {}
            self.sub_areas = {}
            self.sub_area_members = {}
            self.managed_labels = {}
            self.settings = dict(DEFAULT_SETTINGS)
            self.unassigned_collapsed = False
            self.overrides = empty_overrides()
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
                # Als Label in HA: True/False, None = wie übergeordnet (Hauptkategorie: ja)
                "ha_label": None if c.get("ha_label") is None else bool(c["ha_label"]),
                "color": str(c["color"]) if c.get("color") else None,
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
        self.managed_labels = {
            str(k): {"label_id": str(v["label_id"]), "created": bool(v.get("created", False))}
            for k, v in data.get("managed_labels", {}).items()
            if isinstance(v, dict) and v.get("label_id")
        }
        # Ältere Dateien: Personen-Labels standen in "person_labels"
        for person_id, v in data.get("person_labels", {}).items():
            if isinstance(v, dict) and v.get("label_id"):
                self.managed_labels.setdefault(
                    f"person:{person_id}",
                    {"label_id": str(v["label_id"]), "created": bool(v.get("created", False))},
                )
        self.person_colors = {
            str(k): str(v) for k, v in data.get("person_colors", {}).items() if v
        }
        self.person_icons = {
            str(k): str(v) for k, v in data.get("person_icons", {}).items() if v
        }
        self.device_descriptions = {
            str(k): str(v) for k, v in data.get("device_descriptions", {}).items() if v
        }
        self.sub_areas = {}
        for k, v in data.get("sub_areas", {}).items():
            if not isinstance(v, dict) or not v.get("parent_id"):
                continue
            self.sub_areas[str(k)] = {
                "parent_id": str(v["parent_id"]),
                "name": str(v.get("name", "")),
                "icon": str(v["icon"]) if v.get("icon") else None,
                "color": str(v["color"]) if v.get("color") else None,
                # Ältere Dateien: Schlüssel = HA-Bereich
                "ha_area_id": str(v["ha_area_id"]) if v.get("ha_area_id") else (
                    None if "ha_area_id" in v else str(k)
                ),
            }
        self.sub_area_members = {
            str(k): str(v) for k, v in data.get("sub_area_members", {}).items() if v
        }
        self.settings = clean_settings(data.get("settings"))
        self.unassigned_collapsed = bool(data.get("unassigned_collapsed", False))
        self.overrides = _clean_overrides(data.get("overrides"))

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
        """Speichern von außen (ha_sync.py, overrides.py und migration.py ändern Felder direkt)."""
        await self._async_save(fire_event)

    async def _async_save(self, fire_event: bool = True) -> None:
        await self._store.async_save(
            {
                "categories": self.categories,
                "assignments": self.assignments,
                "person_assignments": self.person_assignments,
                "person_colors": self.person_colors,
                "person_icons": self.person_icons,
                "device_descriptions": self.device_descriptions,
                "sub_areas": self.sub_areas,
                "sub_area_members": self.sub_area_members,
                "managed_labels": self.managed_labels,
                "settings": self.settings,
                "unassigned_collapsed": self.unassigned_collapsed,
                "overrides": self.overrides,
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
        name = clean_name(name)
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

    def category_chain(self, category_id: str | None) -> list[dict[str, Any]]:
        """Die Kategorie und alle übergeordneten, von unten nach oben."""
        by_id = {c["id"]: c for c in self.categories}
        chain: list[dict[str, Any]] = []
        seen: set[str] = set()
        category = by_id.get(category_id) if category_id else None
        while category and category["id"] not in seen:  # Schutz vor Kreisen
            chain.append(category)
            seen.add(category["id"])
            category = by_id.get(category["parent_id"]) if category["parent_id"] else None
        return chain

    def category_labeled(self, category_id: str) -> bool:
        """Wird diese Kategorie als Label abgebildet? (None = wie übergeordnet, oben: ja)"""
        for category in self.category_chain(category_id):
            if category.get("ha_label") is not None:
                return bool(category["ha_label"])
        return True

    def category_color(self, category_id: str) -> str | None:
        """Labelfarbe der Kategorie: eigene, sonst geerbte, sonst Standard aus den Einstellungen."""
        for category in self.category_chain(category_id):
            if category.get("color"):
                return category["color"]
        return self.settings.get("category_color")

    def forget_device(self, device_id: str) -> None:
        """Alles entfernen, was wir zu einem (gelöschten) Gerät gespeichert haben:
        Kategorie, Person, Beschreibung, Label-Unterbereich. Speichern macht der Aufrufer."""
        self.assignments.pop(device_id, None)
        self.person_assignments.pop(device_id, None)
        self.device_descriptions.pop(device_id, None)
        self.sub_area_members.pop(device_id, None)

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
        ha_label: bool | None = None,
        color: str | None = None,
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
            "ha_label": ha_label,
            "color": color or None,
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
        ha_label: bool | None | object = UNCHANGED,
        color: str | None | object = UNCHANGED,
    ) -> dict[str, Any]:
        """Name, Icon, Elternteil, „Geräte anbieten für …“, Label-Einstellung ändern.

        ha_label: True/False/None (None = wie übergeordnet); color: "" = keine.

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
        if ha_label is not UNCHANGED:
            category["ha_label"] = ha_label
        if color is not UNCHANGED:
            category["color"] = color or None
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
        """Alle Kategorien auf einmal auf-/zuklappen.

        „Nicht zugeordnet“ wird nur beim Zuklappen mit erfasst; beim
        Aufklappen bleibt es, wie es ist.
        """
        for category in self.categories:
            category["collapsed"] = collapsed
        if collapsed:
            self.unassigned_collapsed = True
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

    async def async_set_settings(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Einstellungen (teilweise) setzen; liefert die neuen Einstellungen."""
        self.settings = clean_settings(raw, self.settings)
        await self._async_save()
        return self.settings

    async def async_set_device_description(self, device_id: str, text: str | None) -> None:
        """Beschreibung eines Geräts setzen; leer/None = entfernen."""
        text = (text or "").strip()
        if text:
            self.device_descriptions[device_id] = text
        else:
            self.device_descriptions.pop(device_id, None)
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

    async def async_import_overrides(
        self,
        devices: dict[str, dict[str, Any]],
        entities: dict[str, dict[str, Any]],
        imported: dict[str, dict[str, Any]],
    ) -> None:
        """Sollwerte (aus Device Tools) übernehmen. Ersetzt die bisher übernommenen
        Geräte/Entitäten; Originalwerte und der Schalter "active" bleiben."""
        self.overrides["devices"] = devices
        self.overrides["entities"] = entities
        self.overrides["imported"] = imported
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
