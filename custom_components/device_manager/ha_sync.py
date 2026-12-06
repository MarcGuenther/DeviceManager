"""Abgleich mit Home Assistant.

Hier – und nur hier – schreibt der Device Manager in die Daten von HA. Wie er
das tut, legen die globalen Einstellungen fest (store.settings, Zahnrad im Panel):

1. Unterbereiche („subarea_mode“)
   - prefixed: eigener HA-Bereich „<Hauptbereich> · <Kurzname>“
   - own_name: eigener HA-Bereich „<Kurzname>“
   - label:    das Gerät steht in HA im Hauptbereich und trägt ein Label
               „<Kurzname>“; der Unterbereich existiert nur bei uns
   - none:     wie label, aber ohne Label – in HA nur der Hauptbereich
   Beim Wechsel der Art werden vorhandene Unterbereiche umgewandelt.

2. Verwaltete Labels (store.managed_labels)
   - Personen   („person_labels“): Label der Person an ihren Geräten
   - Kategorien („category_labels“ + Häkchen je Kategorie): Labels der ganzen
                Kategorie-Kette an den Geräten (z. B. „Licht“ und „Decke“)
   - Unterbereiche im Label-Modus
   Ein verwaltetes Label gibt es nur, solange es mindestens ein Gerät trägt.
   Es trägt eine kurze Beschreibung, z. B. „Device Manager: Personenlabel“, und
   erscheint nicht in der Label-Ansicht des Panels.

3. Namenskonflikte (überall, wo wir Namen vergeben)
   Der erste behält seinen Namen, weitere bekommen „ 2“, „ 3“ … Fremde Bereiche
   und Labels (nicht von uns) werden nie umbenannt oder übernommen, sie
   blockieren den Namen nur. Bei verwalteten Namen bleiben die Zähler
   lückenlos: Löst sich ein Konflikt auf, rücken die anderen nach.

4. Hauptbereiche, normale Labels, Bereich/Labels von Geräten.

C#-Vergleich: Die Registries von HA sind so etwas wie In-Memory-Repositories
mit Events; async_update_device usw. ändern und speichern sofort.
"""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started

from .const import EVENT_UPDATED, MAX_NAME_LENGTH, SUB_AREA_SEPARATOR
from .store import (
    SUBAREA_AREA_MODES,
    SUBAREA_LABEL,
    SUBAREA_OWN_NAME,
    SUBAREA_PREFIXED,
    UNCHANGED,
    DeviceManagerStore,
    StoreError,
    clean_settings,
)

_LOGGER = logging.getLogger(__name__)

PERSON_LABEL_ICON = "mdi:account"
SUB_LABEL_ICON = "mdi:texture-box"

# Beschreibungen unserer Labels beginnen immer damit; so erkennen wir eigenen
# Text und überschreiben nie eine Beschreibung des Nutzers.
DESC_MARK = "Device Manager:"


# ---------------------------------------------------------------------- Hilfen


def normalize(name: str) -> str:
    """Namen so vergleichen wie HA (Groß-/Kleinschreibung und Leerzeichen egal)."""
    return name.casefold().replace(" ", "")


def with_counter(base: str, number: int) -> str:
    """„Bett links“, „Bett links 2“, „Bett links 3“ …"""
    return base if number <= 1 else f"{base} {number}"


def counter_of(name: str | None, base: str) -> int:
    """Welche Nummer trägt `name` bezogen auf `base`? 1 = ohne Zahl, sehr groß = passt nicht."""
    if not name:
        return 10**6
    match = re.fullmatch(re.escape(base) + r"(?: (\d+))?", name, flags=re.IGNORECASE)
    if not match:
        return 10**6
    return int(match.group(1)) if match.group(1) else 1


def first_free_name(base: str, taken: set[str]) -> str:
    """Erster freier Name: base, base 2, base 3 … (`taken` = normalisierte Namen)."""
    number = 1
    while normalize(with_counter(base, number)) in taken:
        number += 1
    return with_counter(base, number)


def assign_names(
    items: Iterable[tuple[str, str, str | None]], reserved: set[str]
) -> dict[str, str]:
    """Namen mit lückenlosen Zählern vergeben.

    items: (Schlüssel, Grundname, aktueller Name oder None)
    reserved: normalisierte Namen, die fremde Objekte belegen (wird ergänzt)
    Innerhalb gleicher Grundnamen bleibt die bisherige Reihenfolge erhalten
    (kleinste Nummer zuerst); wer neu dazukommt, kommt ans Ende.
    """
    groups: dict[str, list[tuple[str, str, str | None]]] = {}
    for item in items:
        groups.setdefault(normalize(item[1]), []).append(item)
    result: dict[str, str] = {}
    for group in groups.values():
        group.sort(key=lambda it: (counter_of(it[2], it[1]), it[0]))
        number = 1
        for key, base, _current in group:
            while normalize(with_counter(base, number)) in reserved:
                number += 1
            name = with_counter(base, number)
            result[key] = name
            reserved.add(normalize(name))
            number += 1
    return result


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


def sub_area_name(parent_name: str, short_name: str) -> str:
    """„Schlafzimmer · Bett links“."""
    return f"{parent_name}{SUB_AREA_SEPARATOR}{short_name}"


def _description(kind: str, _created: bool) -> str:
    """Kurzer Hinweistext, z. B. „Device Manager: Personenlabel“."""
    return f"{DESC_MARK} {kind}"


def _is_own_description(description: str | None) -> bool:
    return bool(description) and description.startswith(DESC_MARK)


class HaSync:
    """Schreibt die Definitionen des Device Managers nach Home Assistant."""

    def __init__(self, hass: HomeAssistant, store: DeviceManagerStore) -> None:
        self._hass = hass
        self._store = store
        # Nie zwei Abgleiche/Änderungen gleichzeitig
        self._lock = asyncio.Lock()
        self._started = False  # HA fertig gestartet (Personen geladen)
        self._pending_sync: Callable[[], None] | None = None
        self._notify_panel = False
        # In HA gelöschte Personen; ihre Daten werden beim Abgleich entfernt
        self._removed_persons: set[str] = set()
        # Namen, die wir unseren Unterbereichs-Bereichen zuletzt gegeben haben
        # (damit Events unserer eigenen Umbenennungen erkannt werden)
        self._expected_area_names: dict[str, str] = {}

    # ================================================================== Start, Events

    @callback
    def async_start(self) -> list:
        """Listener anmelden; nach dem HA-Start einmal komplett abgleichen."""
        bus = self._hass.bus
        unsubs = [
            bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._on_area_event),
            bus.async_listen(EVENT_STATE_CHANGED, self._on_state_changed),
            bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_device_event),
            bus.async_listen("label_registry_updated", self._on_label_event),
        ]

        @callback
        def _started(_hass: HomeAssistant) -> None:
            self._started = True
            self._hass.async_create_task(self.async_sync_all(purge_unknown=True))

        unsubs.append(async_at_started(self._hass, _started))
        unsubs.append(self._cancel_pending_sync)
        return unsubs

    @callback
    def _on_state_changed(self, event: Event) -> None:
        """Nur Personen: Name geändert, angelegt oder gelöscht (nicht Ortswechsel)."""
        entity_id = event.data.get("entity_id", "")
        if not entity_id.startswith("person."):
            return
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if old is not None and new is not None and old.attributes.get(
            "friendly_name"
        ) == new.attributes.get("friendly_name"):
            return
        if old is not None and new is None:
            self._removed_persons.add(str(old.attributes.get("id") or entity_id))
        self._schedule_sync(notify_panel=True)

    @callback
    def _on_device_event(self, event: Event) -> None:
        action = event.data.get("action")
        if action == "remove":
            self._schedule_sync(notify_panel=False)
        elif action == "update" and "area_id" in (event.data.get("changes") or {}):
            # Bereich in HA umgestellt → Zugehörigkeit zu Label-Unterbereich prüfen
            if event.data.get("device_id") in self._store.sub_area_members:
                self._schedule_sync(notify_panel=True)

    @callback
    def _on_label_event(self, event: Event) -> None:
        """Ein verwaltetes Label wurde in HA gelöscht → wieder anlegen."""
        if event.data.get("action") == "remove" and event.data.get(
            "label_id"
        ) in self.managed_label_ids():
            self._schedule_sync(notify_panel=True)

    @callback
    def _on_area_event(self, event: Event) -> None:
        self._hass.async_create_task(
            self._async_area_changed(event.data.get("action"), event.data.get("area_id"))
        )

    @callback
    def _schedule_sync(self, notify_panel: bool) -> None:
        """Abgleich kurz verzögert (mehrere Änderungen auf einmal = ein Abgleich)."""
        if not self._started:
            return
        self._notify_panel = self._notify_panel or notify_panel
        self._cancel_pending_sync()

        @callback
        def _run(_now: Any) -> None:
            self._pending_sync = None
            notify, self._notify_panel = self._notify_panel, False
            self._hass.async_create_task(self._async_sync_and_notify(notify))

        self._pending_sync = async_call_later(self._hass, 1, _run)

    @callback
    def _cancel_pending_sync(self) -> None:
        if self._pending_sync is not None:
            self._pending_sync()
            self._pending_sync = None

    async def _async_sync_and_notify(self, notify_panel: bool) -> None:
        await self.async_sync_all()
        if notify_panel:
            self._hass.bus.async_fire(EVENT_UPDATED)

    # ================================================================== Gesamtabgleich

    async def async_sync_all(self, purge_unknown: bool = False) -> None:
        """Alles, was wir in HA spiegeln, an unsere Daten angleichen."""
        async with self._lock:
            await self._sync_all_locked(purge_unknown)

    async def _sync_all_locked(self, purge_unknown: bool = False) -> None:
        try:
            changed = self._purge_removed_persons(purge_unknown)
            changed = self._check_members() or changed
            if self._areas_mode():
                self._sync_area_names()
            changed = self._sync_labels() or changed
        except Exception:  # noqa: BLE001 – ein Fehler hier darf das Panel nicht blockieren
            _LOGGER.exception("Device Manager: Abgleich mit Home Assistant fehlgeschlagen")
            return
        if changed:
            await self._store.async_save()

    def _mode(self) -> str:
        return self._store.settings["subarea_mode"]

    def _areas_mode(self, mode: str | None = None) -> bool:
        """Sind Unterbereiche in HA eigene Bereiche? (sonst: label/none, nur bei uns)"""
        return (mode or self._mode()) in SUBAREA_AREA_MODES

    # ================================================================== Personen aufräumen

    @callback
    def _purge_removed_persons(self, purge_unknown: bool) -> bool:
        """Zuordnungen, Farbe und Icon gelöschter Personen entfernen."""
        known = {p["id"] for p in get_persons(self._hass)}
        if not known and purge_unknown:
            return False  # beim Start keine Personen sichtbar: nichts löschen
        store = self._store
        if purge_unknown:
            candidates = (
                set(store.person_assignments.values())
                | set(store.person_colors)
                | set(store.person_icons)
            )
        else:
            candidates = set(self._removed_persons)
        gone = candidates - known
        self._removed_persons.clear()
        if not gone:
            return False
        for device_id in [d for d, p in store.person_assignments.items() if p in gone]:
            del store.person_assignments[device_id]
        for person_id in gone:
            store.person_colors.pop(person_id, None)
            store.person_icons.pop(person_id, None)
        return True

    # ================================================================== Unterbereiche: Hilfen

    def sub_by_any(self, any_id: str | None) -> tuple[str, dict[str, Any]] | None:
        """Unterbereich über seine ID oder die ID seines HA-Bereichs finden."""
        if not any_id:
            return None
        subs = self._store.sub_areas
        if any_id in subs:
            return any_id, subs[any_id]
        for sid, entry in subs.items():
            if entry.get("ha_area_id") == any_id:
                return sid, entry
        return None

    def _sub_ha_ids(self) -> set[str]:
        return {e["ha_area_id"] for e in self._store.sub_areas.values() if e.get("ha_area_id")}

    def _main_area(self, area_id: str) -> Any:
        """HA-Hauptbereich holen (kein Unterbereich)."""
        area = ar.async_get(self._hass).async_get_area(area_id)
        if area is None:
            raise StoreError("not_found", "Der Bereich wurde nicht gefunden.")
        if area_id in self._sub_ha_ids():
            raise StoreError("invalid_parent", "Unterbereiche können keine weiteren Unterbereiche haben.")
        return area

    def _children_of(self, parent_id: str) -> list[str]:
        return [sid for sid, e in self._store.sub_areas.items() if e["parent_id"] == parent_id]

    def _clean_name(self, name: str) -> str:
        name = (name or "").strip()[:MAX_NAME_LENGTH]
        if not name:
            raise StoreError("invalid_name", "Der Name darf nicht leer sein.")
        return name

    def _area_names_taken(self, exclude: Iterable[str] = ()) -> set[str]:
        skip = set(exclude)
        return {
            normalize(a.name) for a in ar.async_get(self._hass).async_list_areas() if a.id not in skip
        }

    def _check_floor(self, floor_id: str | None) -> None:
        if floor_id and fr.async_get(self._hass).async_get_floor(floor_id) is None:
            raise StoreError("not_found", "Die Etage wurde nicht gefunden.")

    def _target_area_base(self, entry: dict[str, Any], parent_name: str) -> str:
        if self._mode() == SUBAREA_PREFIXED:
            return sub_area_name(parent_name, entry["name"])
        return entry["name"]

    @callback
    def _sync_area_names(self) -> None:
        """Namen der Unterbereichs-Bereiche (prefixed/own_name) mit Zählern setzen."""
        areas = ar.async_get(self._hass)
        subs = {
            sid: e for sid, e in self._store.sub_areas.items()
            if e.get("ha_area_id") and areas.async_get_area(e["ha_area_id"])
        }
        items = []
        for sid, e in subs.items():
            parent = areas.async_get_area(e["parent_id"])
            if parent is None:
                continue
            current = areas.async_get_area(e["ha_area_id"]).name
            items.append((sid, self._target_area_base(e, parent.name), current))
        reserved = self._area_names_taken(exclude=[e["ha_area_id"] for e in subs.values()])
        targets = assign_names(items, reserved)
        self._rename_two_phase(
            {subs[sid]["ha_area_id"]: name for sid, name in targets.items()},
            get_name=lambda aid: areas.async_get_area(aid).name,
            rename=lambda aid, name: areas.async_update(aid, name=name),
        )
        self._expected_area_names = {subs[sid]["ha_area_id"]: n for sid, n in targets.items()}

    @staticmethod
    def _rename_two_phase(
        targets: dict[str, str],
        get_name: Callable[[str], str],
        rename: Callable[[str, str], Any],
    ) -> None:
        """Umbenennen ohne Zwischenkonflikte: erst auf eindeutige Zwischennamen,
        dann auf die Zielnamen (z. B. „X 2“ → „X“, während „X“ → „Y“ wird)."""
        todo = {oid: name for oid, name in targets.items() if get_name(oid) != name}
        for oid in todo:
            rename(oid, f"~dm~{oid}")
        for oid, name in todo.items():
            try:
                rename(oid, name)
            except ValueError:
                _LOGGER.warning("Device Manager: Name „%s“ ist belegt", name)

    @callback
    def _check_members(self) -> bool:
        """Label-Modus: Gerät gehört nur zum Unterbereich, solange es in HA im
        Hauptbereich steht (wer es in HA woanders hinschiebt, verlässt ihn)."""
        store = self._store
        devices = dr.async_get(self._hass)
        changed = False
        for device_id, sid in list(store.sub_area_members.items()):
            entry = store.sub_areas.get(sid)
            device = devices.async_get(device_id)
            if (
                entry is None
                or entry.get("ha_area_id")
                or device is None
                or device.area_id != entry["parent_id"]
            ):
                del store.sub_area_members[device_id]
                changed = True
        return changed

    # ================================================================== Verwaltete Labels

    def managed_label_ids(self) -> set[str]:
        """IDs aller Labels, die wir pflegen (in der Label-Ansicht ausgeblendet)."""
        return {e["label_id"] for e in self._store.managed_labels.values()}

    def category_labeled(self, category_id: str) -> bool:
        """Wird diese Kategorie als Label abgebildet? (None = wie übergeordnet, oben: ja)"""
        cats = {c["id"]: c for c in self._store.categories}
        cat = cats.get(category_id)
        seen: set[str] = set()
        while cat and cat["id"] not in seen:
            if cat.get("ha_label") is not None:
                return bool(cat["ha_label"])
            seen.add(cat["id"])
            cat = cats.get(cat["parent_id"]) if cat["parent_id"] else None
        return True

    def category_color(self, category_id: str) -> str | None:
        cats = {c["id"]: c for c in self._store.categories}
        cat = cats.get(category_id)
        seen: set[str] = set()
        while cat and cat["id"] not in seen:
            if cat.get("color"):
                return cat["color"]
            seen.add(cat["id"])
            cat = cats.get(cat["parent_id"]) if cat["parent_id"] else None
        return self._store.settings.get("category_color")

    def _category_chain(self, category_id: str) -> list[dict[str, Any]]:
        cats = {c["id"]: c for c in self._store.categories}
        chain, cat, seen = [], cats.get(category_id), set()
        while cat and cat["id"] not in seen:
            chain.append(cat)
            seen.add(cat["id"])
            cat = cats.get(cat["parent_id"]) if cat["parent_id"] else None
        return chain

    def _wanted(self) -> tuple[dict[str, dict[str, Any]], dict[str, set[str]]]:
        """Welche Labels sollen existieren und welches Gerät trägt welche?

        → ({Schlüssel: {base, color, icon, what}}, {device_id: {Schlüssel}})
        """
        store = self._store
        settings = store.settings
        devices = dr.async_get(self._hass)
        existing = {d.id for d in devices.devices.values()}
        specs: dict[str, dict[str, Any]] = {}
        per_device: dict[str, set[str]] = {}

        if settings.get("person_labels"):
            persons = {p["id"]: p for p in get_persons(self._hass)}
            for device_id, person_id in store.person_assignments.items():
                if device_id not in existing or person_id not in persons:
                    continue
                key = f"person:{person_id}"
                per_device.setdefault(device_id, set()).add(key)
                if key not in specs:
                    name = persons[person_id]["name"]
                    specs[key] = {
                        "base": name,
                        "color": store.person_colors.get(person_id),
                        "icon": store.person_icons.get(person_id) or PERSON_LABEL_ICON,
                        "what": "Personenlabel",
                    }

        if settings.get("category_labels"):
            for device_id, category_id in store.assignments.items():
                if device_id not in existing:
                    continue
                for cat in self._category_chain(category_id):  # ganze Kette
                    if not self.category_labeled(cat["id"]):
                        continue
                    key = f"cat:{cat['id']}"
                    per_device.setdefault(device_id, set()).add(key)
                    if key not in specs:
                        specs[key] = {
                            "base": cat["name"],
                            "color": self.category_color(cat["id"]),
                            "icon": cat.get("icon"),
                            "what": "Kategorielabel",
                        }

        if self._mode() == SUBAREA_LABEL:
            for device_id, sid in store.sub_area_members.items():
                entry = store.sub_areas.get(sid)
                if device_id not in existing or entry is None:
                    continue
                key = f"sub:{sid}"
                per_device.setdefault(device_id, set()).add(key)
                if key not in specs:
                    specs[key] = {
                        "base": entry["name"],
                        "color": entry.get("color") or settings.get("subarea_color"),
                        "icon": entry.get("icon") or SUB_LABEL_ICON,
                        "what": "Unterbereichslabel",
                    }
        return specs, per_device

    @callback
    def _sync_labels(self) -> bool:
        """Verwaltete Labels anlegen, benennen, gestalten, aufräumen und an die
        Geräte hängen. True = Store geändert."""
        store = self._store
        labels = lr.async_get(self._hass)
        devices = dr.async_get(self._hass)
        specs, per_device = self._wanted()
        changed = False

        # 1) Nicht mehr gewollte Labels: von Geräten nehmen, eigene löschen
        for key in [k for k in store.managed_labels if k not in specs]:
            entry = store.managed_labels.pop(key)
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
        for key in [k for k, e in store.managed_labels.items() if labels.async_get_label(e["label_id"]) is None]:
            del store.managed_labels[key]
            changed = True

        # 2) Namen vergeben: fremde Labels und übernommene (alte) blockieren
        managed = store.managed_labels
        fixed_ids = {e["label_id"] for e in managed.values() if not e["created"]}
        own_ids = {e["label_id"] for e in managed.values() if e["created"]}
        reserved = {
            normalize(label.name)
            for label in labels.async_list_labels()
            if label.label_id not in own_ids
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
        self._rename_two_phase(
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
                    description=_description(spec["what"], True),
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
            desc = _description(spec["what"], created)
            if label.description != desc and (
                created or not label.description or _is_own_description(label.description)
            ):
                kwargs["description"] = desc
            if kwargs:
                labels.async_update(label.label_id, **kwargs)

        # 5) Jedes Gerät trägt genau seine verwalteten Labels (andere bleiben)
        managed_ids = self.managed_label_ids()
        label_of = {k: e["label_id"] for k, e in managed.items()}
        for device in list(devices.devices.values()):
            wanted = {label_of[k] for k in per_device.get(device.id, ()) if k in label_of}
            current = set(device.labels)
            new = (current - managed_ids) | wanted
            if new != current:
                devices.async_update_device(device.id, labels=new)
        return changed

    # ================================================================== Bereichs-Events

    async def _async_area_changed(self, action: str | None, area_id: str | None) -> None:
        """Bereiche wurden in HA geändert (auch durch uns): Unterbereiche nachziehen."""
        if not area_id:
            return
        async with self._lock:
            store = self._store
            changed = False
            if action == "remove":
                found = self.sub_by_any(area_id)
                if found and found[1].get("ha_area_id") == area_id:
                    del store.sub_areas[found[0]]
                    changed = True
                # Hauptbereich gelöscht: HA-Unterbereiche werden normale Bereiche,
                # Label-Unterbereiche verschwinden
                for sid in self._children_of(area_id):
                    del store.sub_areas[sid]
                    changed = True
                for device_id in [d for d, s in store.sub_area_members.items() if s not in store.sub_areas]:
                    del store.sub_area_members[device_id]
            elif action == "update":
                area = ar.async_get(self._hass).async_get_area(area_id)
                found = self.sub_by_any(area_id)
                if area is not None and found and found[1].get("ha_area_id") == area_id:
                    sid, entry = found
                    if area.name != self._expected_area_names.get(area_id):
                        # Vom Nutzer in HA umbenannt → neuer Grundname
                        if self._mode() == SUBAREA_PREFIXED:
                            parent = ar.async_get(self._hass).async_get_area(entry["parent_id"])
                            prefix = sub_area_name(parent.name, "") if parent else None
                            if prefix and area.name.startswith(prefix) and len(area.name) > len(prefix):
                                entry["name"] = area.name[len(prefix):]
                            else:
                                del store.sub_areas[sid]  # passt nicht mehr → normaler Bereich
                        else:
                            entry["name"] = area.name
                        changed = True
            elif action != "create":
                return
            if changed:
                await store.async_save()
            # Namen/Labels neu ordnen (z. B. Hauptbereich umbenannt, Zähler nachziehen)
            await self._sync_all_locked()

    # ================================================================== Unterbereiche anlegen/ändern

    def _new_sub_area_in_ha(self, sid: str, entry: dict[str, Any], parent: Any) -> str:
        """HA-Bereich für einen Unterbereich anlegen (Name mit Zähler, Etage des Hauptbereichs)."""
        name = first_free_name(self._target_area_base(entry, parent.name), self._area_names_taken())
        area = ar.async_get(self._hass).async_create(
            name, floor_id=parent.floor_id, icon=entry.get("icon") or None
        )
        self._expected_area_names[area.id] = name
        return area.id

    async def async_create_sub_area(
        self, parent_id: str, name: str, icon: str | None, color: str | None = None
    ) -> str:
        """Unterbereich anlegen; liefert die ID, unter der ihn das Panel kennt."""
        async with self._lock:
            parent = self._main_area(parent_id)
            entry = {
                "parent_id": parent_id,
                "name": self._clean_name(name),
                "icon": icon or None,
                "color": color or None,
                "ha_area_id": None,
            }
            if not self._areas_mode():
                sid = uuid.uuid4().hex
            else:
                area_id = self._new_sub_area_in_ha("new", entry, parent)
                entry["ha_area_id"] = area_id
                sid = area_id  # HA-Bereich und Unterbereich haben dieselbe ID
            self._store.sub_areas[sid] = entry
            await self._store.async_save()
            await self._sync_all_locked()
            return entry["ha_area_id"] or sid

    async def async_update_sub_area(
        self,
        any_id: str,
        name: str | None,
        icon: str | None,
        color: str | None | object = UNCHANGED,
    ) -> None:
        """Kurzname, Icon, Farbe eines Unterbereichs ändern ("" = keins)."""
        async with self._lock:
            found = self.sub_by_any(any_id)
            if found is None:
                raise StoreError("not_found", "Der Unterbereich wurde nicht gefunden.")
            _sid, entry = found
            if name is not None:
                entry["name"] = self._clean_name(name)
            if icon is not None:
                entry["icon"] = icon or None
                if entry.get("ha_area_id"):
                    ar.async_get(self._hass).async_update(entry["ha_area_id"], icon=icon or None)
            if color is not UNCHANGED:
                entry["color"] = color or None
            await self._store.async_save()
            await self._sync_all_locked()  # vergibt Namen (mit Zählern) neu

    async def async_delete_sub_area(self, any_id: str) -> None:
        """Unterbereich löschen. Seine Geräte kommen in den Hauptbereich."""
        async with self._lock:
            found = self.sub_by_any(any_id)
            if found is None:
                raise StoreError("not_found", "Der Unterbereich wurde nicht gefunden.")
            sid, entry = found
            store = self._store
            if entry.get("ha_area_id"):
                devices = dr.async_get(self._hass)
                for device in dr.async_entries_for_area(devices, entry["ha_area_id"]):
                    devices.async_update_device(device.id, area_id=entry["parent_id"])
                del store.sub_areas[sid]  # vor dem Löschen, damit das Event nichts tut
                if ar.async_get(self._hass).async_get_area(entry["ha_area_id"]):
                    ar.async_get(self._hass).async_delete(entry["ha_area_id"])
            else:
                del store.sub_areas[sid]
                for device_id in [d for d, s in store.sub_area_members.items() if s == sid]:
                    del store.sub_area_members[device_id]
            await store.async_save()
            await self._sync_all_locked()

    # ---- Umwandlungen zwischen „HA-Bereich“ und „nur Label“ (für Modus-Wechsel und Umhängen)

    def _area_sub_to_label(self, sid: str, entry: dict[str, Any]) -> None:
        """HA-Unterbereich → Label-Unterbereich: Geräte in den Hauptbereich, Bereich löschen."""
        areas = ar.async_get(self._hass)
        devices = dr.async_get(self._hass)
        area_id = entry["ha_area_id"]
        area = areas.async_get_area(area_id)
        if area is not None:
            entry["icon"] = entry.get("icon") or area.icon
            for device in dr.async_entries_for_area(devices, area_id):
                devices.async_update_device(device.id, area_id=entry["parent_id"])
                self._store.sub_area_members[device.id] = sid
        entry["ha_area_id"] = None
        if area is not None:
            areas.async_delete(area_id)

    def _label_sub_to_area(self, sid: str, entry: dict[str, Any]) -> str | None:
        """Label-Unterbereich → eigener HA-Bereich; Mitglieder ziehen dorthin um."""
        parent = ar.async_get(self._hass).async_get_area(entry["parent_id"])
        if parent is None:
            return None
        area_id = self._new_sub_area_in_ha(sid, entry, parent)
        entry["ha_area_id"] = area_id
        devices = dr.async_get(self._hass)
        for device_id in [d for d, s in self._store.sub_area_members.items() if s == sid]:
            if devices.async_get(device_id):
                devices.async_update_device(device_id, area_id=area_id)
            del self._store.sub_area_members[device_id]
        return area_id

    def _sub_to_main(self, sid: str, entry: dict[str, Any], floor_id: Any) -> None:
        """Unterbereich wird eigenständiger Hauptbereich (Name = Kurzname mit Zähler)."""
        areas = ar.async_get(self._hass)
        parent = areas.async_get_area(entry["parent_id"])
        floor = (parent.floor_id if parent else None) if floor_id is UNCHANGED else (floor_id or None)
        if entry.get("ha_area_id"):
            area_id = entry["ha_area_id"]
            del self._store.sub_areas[sid]
            name = first_free_name(entry["name"], self._area_names_taken(exclude=[area_id]))
            areas.async_update(area_id, name=name, floor_id=floor)
            return
        name = first_free_name(entry["name"], self._area_names_taken())
        area = areas.async_create(name, floor_id=floor, icon=entry.get("icon") or None)
        devices = dr.async_get(self._hass)
        for device_id in [d for d, s in self._store.sub_area_members.items() if s == sid]:
            if devices.async_get(device_id):
                devices.async_update_device(device_id, area_id=area.id)
            del self._store.sub_area_members[device_id]
        del self._store.sub_areas[sid]

    # ================================================================== Hauptbereiche

    async def async_create_area(self, name: str, icon: str | None, floor_id: str | None) -> str:
        """Hauptbereich in HA anlegen (bei Namensgleichheit mit Zähler)."""
        async with self._lock:
            self._check_floor(floor_id)
            name = first_free_name(self._clean_name(name), self._area_names_taken())
            area = ar.async_get(self._hass).async_create(
                name, floor_id=floor_id or None, icon=icon or None
            )
            return area.id

    async def async_update_area(
        self, area_id: str, name: str | None, icon: str | None, floor_id: str | None | object
    ) -> None:
        """Hauptbereich ändern. Neue Etage gilt auch für seine HA-Unterbereiche."""
        async with self._lock:
            self._main_area(area_id)
            areas = ar.async_get(self._hass)
            kwargs: dict[str, Any] = {}
            if name is not None:
                kwargs["name"] = first_free_name(
                    self._clean_name(name), self._area_names_taken(exclude=[area_id])
                )
            if icon is not None:
                kwargs["icon"] = icon or None
            if floor_id is not UNCHANGED:
                self._check_floor(floor_id)
                kwargs["floor_id"] = floor_id or None
            if kwargs:
                areas.async_update(area_id, **kwargs)
            if "floor_id" in kwargs:
                for sid in self._children_of(area_id):
                    ha_id = self._store.sub_areas[sid].get("ha_area_id")
                    if ha_id and areas.async_get_area(ha_id):
                        areas.async_update(ha_id, floor_id=kwargs["floor_id"])
            await self._sync_all_locked()  # Namen der Unterbereiche nachziehen

    async def async_delete_area(self, area_id: str, delete_subs: bool) -> None:
        """Hauptbereich löschen; Unterbereiche löschen oder zu Hauptbereichen machen."""
        async with self._lock:
            self._main_area(area_id)
            store = self._store
            areas = ar.async_get(self._hass)
            for sid in self._children_of(area_id):
                entry = store.sub_areas[sid]
                if delete_subs:
                    del store.sub_areas[sid]
                    if entry.get("ha_area_id") and areas.async_get_area(entry["ha_area_id"]):
                        areas.async_delete(entry["ha_area_id"])
                    for device_id in [d for d, s in store.sub_area_members.items() if s == sid]:
                        del store.sub_area_members[device_id]
                else:
                    self._sub_to_main(sid, entry, UNCHANGED)
            areas.async_delete(area_id)
            await store.async_save()
            await self._sync_all_locked()

    async def async_move_area(
        self, any_id: str, parent_id: str | None, floor_id: str | None | object = UNCHANGED
    ) -> None:
        """Bereich umhängen: zum Unterbereich, zum Hauptbereich, auf andere Etage."""
        async with self._lock:
            store = self._store
            areas = ar.async_get(self._hass)
            found = self.sub_by_any(any_id)

            if parent_id is not None:
                parent = self._main_area(parent_id)
                if found:  # Unterbereich bekommt anderen Hauptbereich
                    sid, entry = found
                    if entry["parent_id"] == parent_id:
                        return
                    entry["parent_id"] = parent_id
                    if entry.get("ha_area_id"):
                        areas.async_update(entry["ha_area_id"], floor_id=parent.floor_id)
                    else:
                        devices = dr.async_get(self._hass)
                        for device_id in [d for d, s in store.sub_area_members.items() if s == sid]:
                            if devices.async_get(device_id):
                                devices.async_update_device(device_id, area_id=parent_id)
                else:  # Hauptbereich wird Unterbereich
                    area = self._main_area(any_id)
                    if any_id == parent_id:
                        raise StoreError("invalid_parent", "Ein Bereich kann nicht in sich selbst liegen.")
                    if self._children_of(any_id):
                        raise StoreError(
                            "invalid_parent",
                            "Ein Bereich mit Unterbereichen kann selbst kein Unterbereich werden.",
                        )
                    entry = {
                        "parent_id": parent_id,
                        "name": area.name,
                        "icon": area.icon,
                        "color": None,
                        "ha_area_id": any_id,
                    }
                    store.sub_areas[any_id] = entry
                    if not self._areas_mode():
                        self._area_sub_to_label(any_id, entry)
                    else:
                        areas.async_update(any_id, floor_id=parent.floor_id)
            elif found:  # Unterbereich wird Hauptbereich
                self._sub_to_main(found[0], found[1], floor_id)
            else:  # Hauptbereich: nur Etage
                self._main_area(any_id)
                if floor_id is not UNCHANGED:
                    self._check_floor(floor_id)
                    areas.async_update(any_id, floor_id=floor_id or None)
                    for sid in self._children_of(any_id):
                        ha_id = store.sub_areas[sid].get("ha_area_id")
                        if ha_id and areas.async_get_area(ha_id):
                            areas.async_update(ha_id, floor_id=floor_id or None)
            await store.async_save()
            await self._sync_all_locked()

    # ================================================================== Einstellungen

    def _settings_changes(self, new: dict[str, Any]) -> list[str]:
        """Was würde sich in HA ändern? (für die Vorschau im Panel)"""
        old = self._store.settings
        store = self._store
        lines: list[str] = []
        subs = list(store.sub_areas.values())
        old_mode, new_mode = old["subarea_mode"], new["subarea_mode"]
        if new_mode != old_mode and subs:
            n = len(subs)
            old_area, new_area = self._areas_mode(old_mode), self._areas_mode(new_mode)
            if old_area and not new_area:
                ha_ids = [e["ha_area_id"] for e in subs if e.get("ha_area_id")]
                devs = sum(len(dr.async_entries_for_area(dr.async_get(self._hass), a)) for a in ha_ids)
                how = "als Label abgebildet" if new_mode == SUBAREA_LABEL else "nur noch im Device Manager geführt"
                lines.append(
                    f"{n} Unterbereich(e) werden in HA als Bereich gelöscht und {how}; "
                    f"{devs} Gerät(e) kommen in ihren Hauptbereich."
                )
            elif new_area and not old_area:
                devs = len(store.sub_area_members)
                extra = ", die Unterbereichs-Labels entfallen" if old_mode == SUBAREA_LABEL else ""
                lines.append(
                    f"{n} Unterbereich(e) werden in HA als eigene Bereiche angelegt; "
                    f"{devs} Gerät(e) ziehen dorthin um{extra}."
                )
            elif not new_area:
                # label ↔ none: nur die Labels der Unterbereiche kommen bzw. gehen
                lines.append(
                    "Unterbereichs-Labels werden in HA angelegt und an die Geräte gehängt."
                    if new_mode == SUBAREA_LABEL
                    else f"Die Labels von {n} Unterbereich(en) werden aus HA entfernt; "
                    "die Unterbereiche gibt es dann nur noch im Device Manager."
                )
            else:
                example = subs[0]
                parent = ar.async_get(self._hass).async_get_area(example["parent_id"])
                old_name = sub_area_name(parent.name, example["name"]) if parent else example["name"]
                new_name = example["name"] if new["subarea_mode"] == SUBAREA_OWN_NAME else old_name
                if old["subarea_mode"] == SUBAREA_OWN_NAME:
                    old_name, new_name = example["name"], old_name
                lines.append(
                    f"{n} Bereich(e) in HA werden umbenannt, z. B. „{old_name}“ → „{new_name}“ "
                    "(bei gleichen Namen mit Zähler)."
                )
        for key, title in (("person_labels", "Personen"), ("category_labels", "Kategorien")):
            if new[key] != old[key]:
                prefix = "person:" if key == "person_labels" else "cat:"
                count = sum(1 for k in store.managed_labels if k.startswith(prefix))
                lines.append(
                    f"{title}-Labels werden in HA angelegt und an die Geräte gehängt."
                    if new[key]
                    else f"{count} {title}-Label(s) werden aus HA entfernt."
                )
        return lines

    def async_preview_settings(self, raw: dict[str, Any]) -> list[str]:
        return self._settings_changes(clean_settings(raw, self._store.settings))

    async def async_apply_settings(self, raw: dict[str, Any]) -> dict[str, Any]:
        """Einstellungen übernehmen; Unterbereiche bei Bedarf umwandeln."""
        async with self._lock:
            store = self._store
            new = clean_settings(raw, store.settings)
            old_mode, new_mode = store.settings["subarea_mode"], new["subarea_mode"]
            store.settings = new
            # Nur beim Wechsel zwischen „eigener Bereich“ und „nur bei uns“ (label/none)
            # werden Unterbereiche umgewandelt; label ↔ none regelt _sync_labels
            if self._areas_mode(old_mode) != self._areas_mode(new_mode):
                if not self._areas_mode(new_mode):
                    for sid, entry in list(store.sub_areas.items()):
                        if entry.get("ha_area_id"):
                            self._area_sub_to_label(sid, entry)
                else:
                    for sid, entry in list(store.sub_areas.items()):
                        if not entry.get("ha_area_id"):
                            self._label_sub_to_area(sid, entry)
            await store.async_save()
            await self._sync_all_locked()
            return store.settings

    # ================================================================== Labels selbst (normale)

    def _normal_label(self, label_id: str) -> Any:
        if label_id in self.managed_label_ids():
            raise StoreError(
                "protected", "Dieses Label wird vom Device Manager automatisch verwaltet."
            )
        label = lr.async_get(self._hass).async_get_label(label_id)
        if label is None:
            raise StoreError("not_found", "Das Label wurde nicht gefunden.")
        return label

    def _label_names_taken(self, exclude: str | None = None) -> set[str]:
        return {
            normalize(label.name)
            for label in lr.async_get(self._hass).async_list_labels()
            if label.label_id != exclude
        }

    async def async_create_label(
        self, name: str, icon: str | None, color: str | None, description: str | None = None
    ) -> str:
        """Label in HA anlegen (bei Namensgleichheit mit Zähler)."""
        name = first_free_name(self._clean_name(name), self._label_names_taken())
        label = lr.async_get(self._hass).async_create(
            name, icon=icon or None, color=color or None, description=description or None
        )
        return label.label_id

    async def async_update_label(
        self,
        label_id: str,
        name: str | None,
        icon: str | None,
        color: str | None,
        description: str | None = None,
    ) -> None:
        """Label ändern. None = unverändert, "" = entfernen."""
        self._normal_label(label_id)
        kwargs: dict[str, Any] = {}
        if name is not None:
            kwargs["name"] = first_free_name(self._clean_name(name), self._label_names_taken(label_id))
        if icon is not None:
            kwargs["icon"] = icon or None
        if color is not None:
            kwargs["color"] = color or None
        if description is not None:
            kwargs["description"] = description.strip() or None
        if kwargs:
            lr.async_get(self._hass).async_update(label_id, **kwargs)

    async def async_delete_label(self, label_id: str) -> None:
        """Label löschen. HA entfernt es dabei auch von allen Geräten/Entitäten."""
        self._normal_label(label_id)
        lr.async_get(self._hass).async_delete(label_id)

    # ================================================================== Geräte

    async def async_set_device_labels(
        self, device_ids: list[str], add: list[str], remove: list[str]
    ) -> None:
        """Normale Labels an Geräten hinzufügen/entfernen (verwaltete sind tabu)."""
        protected = self.managed_label_ids()
        labels = lr.async_get(self._hass)
        for label_id in add:
            if label_id in protected or labels.async_get_label(label_id) is None:
                raise StoreError("not_found", "Das Label wurde nicht gefunden.")
        devices = dr.async_get(self._hass)
        if any(devices.async_get(d) is None for d in device_ids):
            raise StoreError("not_found", "Ein Gerät wurde nicht gefunden.")
        add_set, remove_set = set(add), set(remove) - protected
        for device_id in device_ids:
            current = set(devices.async_get(device_id).labels)
            new = (current - remove_set) | add_set
            if new != current:
                devices.async_update_device(device_id, labels=new)

    async def async_set_entity_labels(
        self, entity_ids: list[str], add: list[str], remove: list[str]
    ) -> None:
        """Normale Labels an Entitäten hinzufügen/entfernen (verwaltete sind tabu)."""
        protected = self.managed_label_ids()
        labels = lr.async_get(self._hass)
        for label_id in add:
            if label_id in protected or labels.async_get_label(label_id) is None:
                raise StoreError("not_found", "Das Label wurde nicht gefunden.")
        entities = er.async_get(self._hass)
        entries = [entities.async_get(entity_id) for entity_id in entity_ids]
        if any(entry is None for entry in entries):
            raise StoreError("not_found", "Eine Entität wurde nicht gefunden.")
        add_set, remove_set = set(add), set(remove) - protected
        for entry in entries:
            current = set(entry.labels)
            new = (current - remove_set) | add_set
            if new != current:
                entities.async_update_entity(entry.entity_id, labels=new)

    async def async_set_device_area(self, device_ids: list[str], target: str | None) -> None:
        """Bereich von Geräten setzen. target: HA-Bereich, Label-Unterbereich oder None."""
        async with self._lock:
            store = self._store
            devices = dr.async_get(self._hass)
            if any(devices.async_get(d) is None for d in device_ids):
                raise StoreError("not_found", "Ein Gerät wurde nicht gefunden.")
            found = self.sub_by_any(target)
            if found and not found[1].get("ha_area_id"):
                # Label-Unterbereich: in HA der Hauptbereich, bei uns die Zugehörigkeit
                sid, entry = found
                for device_id in device_ids:
                    devices.async_update_device(device_id, area_id=entry["parent_id"])
                    store.sub_area_members[device_id] = sid
            else:
                if target is not None and ar.async_get(self._hass).async_get_area(target) is None:
                    raise StoreError("not_found", "Der Bereich wurde nicht gefunden.")
                for device_id in device_ids:
                    devices.async_update_device(device_id, area_id=target)
                    store.sub_area_members.pop(device_id, None)
            await store.async_save()
            await self._sync_all_locked()

    # ================================================================== Daten fürs Panel

    def panel_areas(self) -> list[dict[str, Any]]:
        """Bereiche fürs Panel: HA-Bereiche plus Label-Unterbereiche, einheitlich."""
        areas = ar.async_get(self._hass)
        area_list = list(areas.async_list_areas())
        ids = {a.id for a in area_list}
        sub_by_ha = {e["ha_area_id"]: (sid, e) for sid, e in self._store.sub_areas.items() if e.get("ha_area_id")}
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
                }
            )
        for sid, entry in self._store.sub_areas.items():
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
                    "label_id": (self._store.managed_labels.get(f"sub:{sid}") or {}).get("label_id"),
                }
            )
        return result

    def panel_device_area(self, device: Any) -> str | None:
        """Bereich eines Geräts aus Sicht des Panels (Label-Unterbereich vor HA-Bereich)."""
        sid = self._store.sub_area_members.get(device.id)
        if sid and sid in self._store.sub_areas:
            return sid
        return device.area_id
