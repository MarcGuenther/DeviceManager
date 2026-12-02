"""Abgleich mit Home Assistant.

Hier – und nur hier – schreibt der Device Manager in die Daten von HA:

1. Personen-Labels
   Jede Person, der mindestens ein Gerät zugeordnet ist, bekommt in HA ein Label
   mit ihrem Namen. Die Geräte der Person tragen dieses Label. Ist kein Gerät
   mehr zugeordnet, wird das Label wieder entfernt (gelöscht nur, wenn wir es
   selbst angelegt haben; ein vorher vorhandenes gleichnamiges Label wird nur
   übernommen und später bloß von den Geräten entfernt).
   Maßgeblich ist immer unsere Zuordnung (store.person_assignments).
   Wird eine Person in HA gelöscht, entfernen wir ihre Geräte-Zuordnungen und
   ihre Farbe automatisch (die Geräte stehen dann unter „Ohne Person“).

2. Unterbereiche
   Ein Unterbereich ist in HA ein ganz normaler Bereich mit dem Namen
   „<Hauptbereich> · <Kurzname>“, z. B. „Schlafzimmer · Bett links“. Welche
   Bereiche Unterbereiche sind, steht in store.sub_areas. Nur eine Ebene.
   Wird der Hauptbereich in HA umbenannt, ziehen die Unterbereiche nach.

3. Hauptbereiche anlegen, ändern, löschen.

4. Bereich und (normale) Labels von Geräten setzen (device registry).

C#-Vergleich: Die Registries von HA sind so etwas wie In-Memory-Repositories
mit Events; async_update_device usw. ändern und speichern sofort.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started

from .const import EVENT_UPDATED, MAX_NAME_LENGTH, SUB_AREA_SEPARATOR
from .store import UNCHANGED, DeviceManagerStore, StoreError

_LOGGER = logging.getLogger(__name__)

PERSON_LABEL_ICON = "mdi:account"

# Beschreibung der Personen-Labels in HA. Beginnt immer mit diesem Kennzeichen,
# damit wir unseren eigenen Text erkennen (und nie eine Beschreibung des
# Nutzers überschreiben).
PERSON_LABEL_DESC_MARK = "Device Manager:"


def person_label_description(person_name: str, created: bool) -> str:
    """Hinweistext für ein Personen-Label (sichtbar in HA unter Einstellungen → Labels)."""
    how = "automatisch angelegt" if created else "übernommen"
    return (
        f"{PERSON_LABEL_DESC_MARK} Label der Person „{person_name}“, {how} und "
        "gepflegt von der Integration Device Manager. Bitte nicht löschen oder "
        "umbenennen – Geräte, Farbe und Icon der Person bitte im Device Manager ändern."
    )


def _is_own_description(description: str | None) -> bool:
    return bool(description) and description.startswith(PERSON_LABEL_DESC_MARK)


def get_persons(hass: HomeAssistant) -> list[dict[str, Any]]:
    """Personen von Home Assistant (Einstellungen → Personen).

    Gelesen über die person.*-Entitäten: Deren Attribut "id" ist die feste ID
    der Person (bleibt gleich, auch wenn die Entity-ID umbenannt wird).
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
    """Name des Unterbereichs in HA: „Schlafzimmer · Bett links“."""
    return f"{parent_name}{SUB_AREA_SEPARATOR}{short_name}"


class HaSync:
    """Schreibt die Definitionen des Device Managers nach Home Assistant."""

    def __init__(self, hass: HomeAssistant, store: DeviceManagerStore) -> None:
        self._hass = hass
        self._store = store
        # Nie zwei Abgleiche gleichzeitig (z. B. Event + Panel-Aufruf)
        self._lock = asyncio.Lock()
        self._started = False  # HA fertig gestartet (Personen geladen)
        self._pending_sync: Any = None  # geplanter verzögerter Abgleich (Abbruch-Funktion)
        self._notify_panel = False  # nach dem Abgleich Panels neu laden lassen
        # In HA gelöschte Personen (IDs), deren Daten beim nächsten Abgleich
        # entfernt werden – sofern sie dann immer noch fehlen
        self._removed_persons: set[str] = set()

    # ------------------------------------------------------------------ Start/Stop

    @callback
    def async_start(self) -> list:
        """Listener anmelden und nach dem HA-Start einmal abgleichen.

        Liefert Abmelde-Funktionen (für entry.async_on_unload).
        """
        unsubs = [
            self._hass.bus.async_listen(ar.EVENT_AREA_REGISTRY_UPDATED, self._on_area_event),
            # Personen umbenannt/angelegt/gelöscht → Labels sofort nachziehen
            self._hass.bus.async_listen(EVENT_STATE_CHANGED, self._on_state_changed),
            # Gerät gelöscht → evtl. hat eine Person kein Gerät mehr
            self._hass.bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_device_event),
            # Personen-Label in HA von Hand gelöscht → wieder anlegen
            self._hass.bus.async_listen("label_registry_updated", self._on_label_event),
        ]

        @callback
        def _started(_hass: HomeAssistant) -> None:
            # Erst jetzt sind alle Personen geladen. Beim Start auch Daten von
            # Personen entfernen, die gelöscht wurden, während HA aus war.
            self._started = True
            self._hass.async_create_task(self.async_sync_person_labels(purge_unknown=True))

        unsubs.append(async_at_started(self._hass, _started))
        unsubs.append(self._cancel_pending_sync)
        return unsubs

    @callback
    def _on_state_changed(self, event: Event) -> None:
        """Nur Personen interessieren, und nur Name oder Anlegen/Löschen.

        state_changed kommt sehr oft (jeder Sensorwert), deshalb hier nur
        billige Prüfungen. Ortswechsel (zu Hause/unterwegs) werden ignoriert.
        """
        entity_id = event.data.get("entity_id", "")
        if not entity_id.startswith("person."):
            return
        old, new = event.data.get("old_state"), event.data.get("new_state")
        if old is not None and new is not None and old.attributes.get(
            "friendly_name"
        ) == new.attributes.get("friendly_name"):
            return
        if old is not None and new is None:
            # Person gelöscht → ihre Zuordnungen und Farbe beim Abgleich entfernen
            self._removed_persons.add(str(old.attributes.get("id") or entity_id))
        self._schedule_person_sync(notify_panel=True)

    @callback
    def _on_label_event(self, event: Event) -> None:
        # Eigene Löschungen (Person ohne Geräte) betreffen das nicht: Dort ist
        # der Eintrag schon entfernt, bevor das Label gelöscht wird.
        if event.data.get("action") == "remove" and event.data.get("label_id") in self.person_label_ids():
            self._schedule_person_sync(notify_panel=True)

    @callback
    def _on_device_event(self, event: Event) -> None:
        if event.data.get("action") == "remove":
            self._schedule_person_sync(notify_panel=False)

    @callback
    def _schedule_person_sync(self, notify_panel: bool) -> None:
        """Abgleich kurz verzögert (mehrere Änderungen auf einmal = ein Abgleich)."""
        if not self._started:
            return  # beim Start wird ohnehin einmal abgeglichen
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
        await self.async_sync_person_labels()
        if notify_panel:
            # Personenname im Panel aktualisieren (Personen liegen nicht im Store)
            self._hass.bus.async_fire(EVENT_UPDATED)

    # ------------------------------------------------------------------ Personen-Labels

    def person_label_ids(self) -> set[str]:
        """IDs aller Labels, die Personen spiegeln (werden in der Label-Ansicht ausgeblendet)."""
        return {entry["label_id"] for entry in self._store.person_labels.values()}

    async def async_sync_person_labels(self, purge_unknown: bool = False) -> None:
        """Personen-Labels in HA an unsere Zuordnungen angleichen.

        Vorher werden Zuordnungen und Farben gelöschter Personen entfernt:
        immer die, deren Löschung gemeldet wurde; mit purge_unknown alle,
        die HA nicht (mehr) kennt (nur beim Start).
        """
        async with self._lock:
            try:
                changed = self._purge_removed_persons(purge_unknown)
                changed = self._sync_person_labels() or changed
            except Exception:  # noqa: BLE001 – ein Fehler hier darf das Panel nicht blockieren
                _LOGGER.exception("Device Manager: Abgleich der Personen-Labels fehlgeschlagen")
                return
            if changed:
                await self._store.async_save()

    @callback
    def _purge_removed_persons(self, purge_unknown: bool) -> bool:
        """Zuordnungen und Farbe gelöschter Personen entfernen. True = Store geändert.

        Die Geräte stehen danach unter „Ohne Person“; das Personen-Label
        räumt der anschließende Abgleich auf.
        """
        known = {p["id"] for p in get_persons(self._hass)}
        if not known and purge_unknown:
            # Beim Start keine Personen sichtbar (z. B. Personen-Integration
            # defekt): sicherheitshalber nichts löschen. Eine gemeldete
            # Löschung der letzten Person wird dagegen ausgeführt.
            return False
        store = self._store
        if purge_unknown:
            candidates = (
                set(store.person_assignments.values())
                | set(store.person_colors)
                | set(store.person_icons)
            )
        else:
            candidates = set(self._removed_persons)
        # Nur, wer jetzt immer noch fehlt (z. B. nicht bei „Personen neu laden“)
        gone = candidates - known
        self._removed_persons.clear()
        if not gone:
            return False
        for device_id in [d for d, p in store.person_assignments.items() if p in gone]:
            del store.person_assignments[device_id]
        for person_id in gone:
            store.person_colors.pop(person_id, None)
            store.person_icons.pop(person_id, None)
        _LOGGER.debug("Device Manager: Daten gelöschter Personen entfernt: %s", gone)
        return True

    @callback
    def _sync_person_labels(self) -> bool:
        """Der eigentliche Abgleich (synchron). True = Store geändert."""
        persons = {p["id"]: p for p in get_persons(self._hass)}
        if not persons and not self._started:
            # Personen (noch) nicht geladen: lieber nichts tun als Labels löschen
            return False

        labels = lr.async_get(self._hass)
        devices = dr.async_get(self._hass)
        store = self._store
        changed = False

        # Wie viele (noch existierende) Geräte hat jede Person?
        counts: dict[str, int] = {}
        for device_id, person_id in store.person_assignments.items():
            if person_id in persons and devices.async_get(device_id) is not None:
                counts[person_id] = counts.get(person_id, 0) + 1

        # 1) Personen mit Geräten: Label sicherstellen (anlegen, übernehmen, umbenennen)
        for person_id in counts:
            name = persons[person_id]["name"]
            color = store.person_colors.get(person_id)
            icon = store.person_icons.get(person_id)
            entry = store.person_labels.get(person_id)
            label = labels.async_get_label(entry["label_id"]) if entry else None
            if label is None:
                label, created = self._find_or_create_label(name, color, icon)
                if label is None:
                    continue
                store.person_labels[person_id] = {"label_id": label.label_id, "created": created}
                changed = True
                if not created:
                    self._adopt_label_devices(person_id, label.label_id)
            elif entry["created"] and label.name != name:
                # Person wurde umbenannt → unser Label auch (nur wenn der Name frei ist)
                other = labels.async_get_label_by_name(name)
                if other is not None and other.label_id != label.label_id:
                    _LOGGER.warning("Device Manager: Label „%s“ gibt es schon, nicht umbenannt", name)
                else:
                    try:
                        labels.async_update(label.label_id, name=name)
                    except ValueError:
                        _LOGGER.warning("Device Manager: Label „%s“ gibt es schon, nicht umbenannt", name)
            # Farbe der Person gilt fürs Label (auch für ein übernommenes).
            # Ohne Farbe: Bei unserem eigenen Label Farbe entfernen, ein
            # übernommenes behält seine.
            if color and label.color != color:
                labels.async_update(label.label_id, color=color)
            elif not color and label.color and store.person_labels[person_id]["created"]:
                labels.async_update(label.label_id, color=None)
            # Icon genauso; ohne eigenes Icon bekommt unser Label mdi:account
            if icon and label.icon != icon:
                labels.async_update(label.label_id, icon=icon)
            elif not icon and store.person_labels[person_id]["created"] and label.icon != PERSON_LABEL_ICON:
                labels.async_update(label.label_id, icon=PERSON_LABEL_ICON)
            # Hinweistext: bei eigenen Labels immer; bei übernommenen nur, wenn
            # dort noch keine (fremde) Beschreibung steht
            created = store.person_labels[person_id]["created"]
            wanted_desc = person_label_description(name, created)
            current_desc = labels.async_get_label(label.label_id).description
            if current_desc != wanted_desc and (
                created or not current_desc or _is_own_description(current_desc)
            ):
                labels.async_update(label.label_id, description=wanted_desc)

        # 2) Personen ohne Geräte (oder gelöscht): Label von den Geräten nehmen,
        #    selbst angelegte Labels löschen
        for person_id in [p for p in store.person_labels if p not in counts]:
            entry = store.person_labels.pop(person_id)
            changed = True
            label_id = entry["label_id"]
            for device in list(devices.devices.values()):
                if label_id in device.labels:
                    devices.async_update_device(device.id, labels=set(device.labels) - {label_id})
            existing = labels.async_get_label(label_id)
            if entry["created"] and existing is not None:
                labels.async_delete(label_id)
            elif existing is not None and _is_own_description(existing.description):
                # Übernommenes Label ist wieder ein normales Label: unseren Hinweis entfernen
                labels.async_update(label_id, description=None)

        # 3) Jedes Gerät trägt genau das Label seiner Person (andere Labels bleiben)
        label_of = {pid: e["label_id"] for pid, e in store.person_labels.items()}
        person_label_ids = set(label_of.values())
        for device in list(devices.devices.values()):
            person_id = store.person_assignments.get(device.id)
            wanted = {label_of[person_id]} if person_id in label_of else set()
            current = set(device.labels)
            new = (current - person_label_ids) | wanted
            if new != current:
                devices.async_update_device(device.id, labels=new)

        return changed

    def _find_or_create_label(
        self, name: str, color: str | None = None, icon: str | None = None
    ) -> tuple[Any, bool]:
        """Label mit diesem Namen übernehmen oder neu anlegen. → (Label, selbst angelegt?)

        Gesucht wird wie HA selbst vergleicht (async_get_label_by_name:
        Groß-/Kleinschreibung und Leerzeichen egal), sonst würde das Anlegen
        an einem „fast gleichen“ Namen scheitern.
        """
        labels = lr.async_get(self._hass)
        existing = labels.async_get_label_by_name(name)
        if existing is not None:
            if existing.label_id in self.person_label_ids():
                # Gehört schon einer anderen Person mit (fast) gleichem Namen
                _LOGGER.warning(
                    "Device Manager: Label „%s“ gehört schon einer anderen Person", name
                )
                return None, False
            return existing, False
        try:
            return labels.async_create(
                name,
                icon=icon or PERSON_LABEL_ICON,
                color=color or None,
                description=person_label_description(name, True),
            ), True
        except ValueError:
            _LOGGER.warning("Device Manager: Label „%s“ konnte nicht angelegt werden", name)
            return None, False

    def _adopt_label_devices(self, person_id: str, label_id: str) -> bool:
        """Ein vorhandenes Label wird Personen-Label: Geräte, die es schon tragen
        und noch keiner Person gehören, werden dieser Person zugeordnet.

        Sonst würde der Abgleich das Label von diesen Geräten entfernen und
        damit von Hand gepflegte Zuordnungen in HA zerstören. Geräte, die schon
        einer anderen Person gehören, behalten diese (ein Gerät = eine Person);
        bei ihnen entfällt das Label.
        """
        changed = False
        assignments = self._store.person_assignments
        for device in dr.async_get(self._hass).devices.values():
            if label_id in device.labels and device.id not in assignments:
                assignments[device.id] = person_id
                changed = True
        return changed

    # ------------------------------------------------------------------ Unterbereiche

    def _clean_short_name(self, name: str) -> str:
        name = (name or "").strip()[:MAX_NAME_LENGTH]
        if not name:
            raise StoreError("invalid_name", "Der Name darf nicht leer sein.")
        return name

    def _area_name_taken(self, name: str, own_id: str | None = None) -> bool:
        """Gibt es (außer own_id) schon einen Bereich mit diesem Namen?

        Vergleich wie in HA (Groß-/Kleinschreibung und Leerzeichen egal). Wir
        prüfen selbst, weil HA beim Umbenennen (async_update) doppelte Namen
        nicht in jedem Fall ablehnt.
        """
        other = ar.async_get(self._hass).async_get_area_by_name(name)
        return other is not None and other.id != own_id

    def _ensure_area_name_free(self, name: str, own_id: str | None = None) -> None:
        if self._area_name_taken(name, own_id):
            raise StoreError("duplicate_name", f"Einen Bereich „{name}“ gibt es bereits.")

    def _main_area(self, area_id: str) -> Any:
        """Hauptbereich holen und prüfen, dass er selbst kein Unterbereich ist."""
        area = ar.async_get(self._hass).async_get_area(area_id)
        if area is None:
            raise StoreError("not_found", "Der Bereich wurde nicht gefunden.")
        if area_id in self._store.sub_areas:
            raise StoreError(
                "invalid_parent", "Unterbereiche können keine weiteren Unterbereiche haben."
            )
        return area

    async def async_create_sub_area(self, parent_id: str, name: str, icon: str | None) -> str:
        """Unterbereich anlegen: HA-Bereich „<Haupt> · <Kurz>“ mit der Etage des Hauptbereichs."""
        async with self._lock:
            parent = self._main_area(parent_id)
            short = self._clean_short_name(name)
            full = sub_area_name(parent.name, short)
            self._ensure_area_name_free(full)
            try:
                area = ar.async_get(self._hass).async_create(
                    full, floor_id=parent.floor_id, icon=icon or None
                )
            except ValueError as err:
                raise StoreError("duplicate_name", f"Einen Bereich „{full}“ gibt es bereits.") from err
            self._store.sub_areas[area.id] = {"parent_id": parent_id, "name": short}
            await self._store.async_save()
            return area.id

    async def async_update_sub_area(
        self, area_id: str, name: str | None, icon: str | None
    ) -> None:
        """Kurzname und/oder Icon eines Unterbereichs ändern (Icon "" = keins)."""
        async with self._lock:
            entry = self._sub(area_id)
            parent = ar.async_get(self._hass).async_get_area(entry["parent_id"])
            if parent is None:
                raise StoreError("not_found", "Der Hauptbereich wurde nicht gefunden.")
            kwargs: dict[str, Any] = {}
            short = entry["name"]
            if name is not None:
                short = self._clean_short_name(name)
                kwargs["name"] = sub_area_name(parent.name, short)
                self._ensure_area_name_free(kwargs["name"], area_id)
            if icon is not None:
                kwargs["icon"] = icon or None
            if kwargs:
                try:
                    ar.async_get(self._hass).async_update(area_id, **kwargs)
                except ValueError as err:
                    raise StoreError(
                        "duplicate_name", f"Einen Bereich „{kwargs.get('name')}“ gibt es bereits."
                    ) from err
            entry["name"] = short
            await self._store.async_save()

    async def async_delete_sub_area(self, area_id: str) -> None:
        """Unterbereich löschen. Seine Geräte kommen in den Hauptbereich."""
        async with self._lock:
            entry = self._sub(area_id)
            devices = dr.async_get(self._hass)
            for device in dr.async_entries_for_area(devices, area_id):
                devices.async_update_device(device.id, area_id=entry["parent_id"])
            if ar.async_get(self._hass).async_get_area(area_id) is not None:
                ar.async_get(self._hass).async_delete(area_id)
            self._store.sub_areas.pop(area_id, None)
            await self._store.async_save()

    def _sub(self, area_id: str) -> dict[str, str]:
        entry = self._store.sub_areas.get(area_id)
        if entry is None:
            raise StoreError("not_found", "Der Unterbereich wurde nicht gefunden.")
        return entry

    @callback
    def _on_area_event(self, event: Event) -> None:
        """Bereiche wurden in HA geändert (auch durch uns selbst)."""
        self._hass.async_create_task(
            self._async_area_changed(event.data.get("action"), event.data.get("area_id"))
        )

    async def _async_area_changed(self, action: str | None, area_id: str | None) -> None:
        """Unterbereiche nachziehen, wenn Bereiche in HA umbenannt/gelöscht werden."""
        if not area_id:
            return
        async with self._lock:
            store = self._store
            areas = ar.async_get(self._hass)
            changed = False

            if action == "remove":
                if store.sub_areas.pop(area_id, None) is not None:
                    changed = True
                # Hauptbereich gelöscht → seine Unterbereiche werden normale Bereiche
                for child_id in [c for c, e in store.sub_areas.items() if e["parent_id"] == area_id]:
                    store.sub_areas.pop(child_id)
                    changed = True

            elif action == "update":
                area = areas.async_get_area(area_id)
                if area is None:
                    return
                # a) Hauptbereich umbenannt → Namen der Unterbereiche anpassen
                for child_id, entry in store.sub_areas.items():
                    if entry["parent_id"] != area_id:
                        continue
                    child = areas.async_get_area(child_id)
                    wanted = sub_area_name(area.name, entry["name"])
                    if child is not None and child.name != wanted:
                        if self._area_name_taken(wanted, child_id):
                            _LOGGER.warning("Device Manager: Bereich „%s“ gibt es schon", wanted)
                            continue
                        try:
                            areas.async_update(child_id, name=wanted)
                        except ValueError:
                            _LOGGER.warning("Device Manager: Bereich „%s“ gibt es schon", wanted)
                # b) Unterbereich direkt in HA umbenannt
                entry = store.sub_areas.get(area_id)
                if entry is not None:
                    parent = areas.async_get_area(entry["parent_id"])
                    prefix = sub_area_name(parent.name, "") if parent else None
                    if prefix and area.name.startswith(prefix) and len(area.name) > len(prefix):
                        short = area.name[len(prefix):]
                        if short != entry["name"]:
                            entry["name"] = short
                            changed = True
                    elif parent is None or not area.name.startswith(prefix or ""):
                        # Passt nicht mehr zum Schema → ab jetzt ein normaler Bereich
                        store.sub_areas.pop(area_id)
                        changed = True

            if changed:
                await store.async_save()

    # ------------------------------------------------------------------ Hauptbereiche

    async def async_create_area(self, name: str, icon: str | None, floor_id: str | None) -> str:
        """Hauptbereich in HA anlegen."""
        async with self._lock:
            name = self._clean_short_name(name)
            self._check_floor(floor_id)
            self._ensure_area_name_free(name)
            try:
                area = ar.async_get(self._hass).async_create(
                    name, floor_id=floor_id or None, icon=icon or None
                )
            except ValueError as err:
                raise StoreError("duplicate_name", f"Einen Bereich „{name}“ gibt es bereits.") from err
            return area.id

    async def async_update_area(
        self,
        area_id: str,
        name: str | None,
        icon: str | None,
        floor_id: str | None | object,
    ) -> None:
        """Hauptbereich ändern. Neue Etage gilt auch für seine Unterbereiche.

        Das Umbenennen der Unterbereiche erledigt _async_area_changed (Event).
        floor_id: UNCHANGED = nicht ändern, None/"" = keine Etage.
        """
        async with self._lock:
            self._main_area(area_id)
            areas = ar.async_get(self._hass)
            kwargs: dict[str, Any] = {}
            if name is not None:
                kwargs["name"] = self._clean_short_name(name)
                self._ensure_area_name_free(kwargs["name"], area_id)
                # Die Unterbereiche heißen danach „<neu> · <Kurz>“ – vorher prüfen,
                # damit nicht nur ein Teil umbenannt werden kann
                for child_id, entry in self._store.sub_areas.items():
                    if entry["parent_id"] == area_id:
                        self._ensure_area_name_free(
                            sub_area_name(kwargs["name"], entry["name"]), child_id
                        )
            if icon is not None:
                kwargs["icon"] = icon or None
            if floor_id is not UNCHANGED:
                self._check_floor(floor_id)
                kwargs["floor_id"] = floor_id or None
            if not kwargs:
                return
            try:
                areas.async_update(area_id, **kwargs)
            except ValueError as err:
                raise StoreError(
                    "duplicate_name", f"Einen Bereich „{kwargs.get('name')}“ gibt es bereits."
                ) from err
            if "floor_id" in kwargs:
                for child_id, entry in self._store.sub_areas.items():
                    if entry["parent_id"] == area_id and areas.async_get_area(child_id):
                        areas.async_update(child_id, floor_id=kwargs["floor_id"])

    async def async_delete_area(self, area_id: str, delete_subs: bool) -> None:
        """Hauptbereich löschen. Geräte verlieren ihren Bereich (macht HA selbst).

        delete_subs: Unterbereiche ebenfalls löschen; sonst werden sie normale
        Bereiche (Name bleibt „Alt · Kurz“).
        """
        async with self._lock:
            self._main_area(area_id)
            areas = ar.async_get(self._hass)
            for child_id in [c for c, e in self._store.sub_areas.items() if e["parent_id"] == area_id]:
                self._store.sub_areas.pop(child_id)
                if delete_subs and areas.async_get_area(child_id):
                    areas.async_delete(child_id)
            areas.async_delete(area_id)
            await self._store.async_save()

    async def async_move_area(
        self, area_id: str, parent_id: str | None, floor_id: str | None | object = UNCHANGED
    ) -> None:
        """Bereich umhängen.

        parent_id gesetzt → wird Unterbereich dieses Hauptbereichs: Name
        „<Haupt> · <Kurz>“, Etage des Hauptbereichs. Kurzname = bisheriger
        Kurzname bzw. bisheriger Name.
        parent_id None → wird (bleibt) Hauptbereich: Name = Kurzname; mit
        floor_id auch die Etage (None/"" = keine), samt seinen Unterbereichen.
        """
        async with self._lock:
            areas = ar.async_get(self._hass)
            area = areas.async_get_area(area_id)
            if area is None:
                raise StoreError("not_found", "Der Bereich wurde nicht gefunden.")
            store = self._store
            entry = store.sub_areas.get(area_id)
            short = entry["name"] if entry else area.name

            if parent_id is not None:
                if parent_id == area_id:
                    raise StoreError("invalid_parent", "Ein Bereich kann nicht in sich selbst liegen.")
                parent = self._main_area(parent_id)
                if any(e["parent_id"] == area_id for e in store.sub_areas.values()):
                    raise StoreError(
                        "invalid_parent",
                        "Ein Bereich mit Unterbereichen kann selbst kein Unterbereich werden.",
                    )
                full = sub_area_name(parent.name, short)
                self._ensure_area_name_free(full, area_id)
                try:
                    areas.async_update(area_id, name=full, floor_id=parent.floor_id)
                except ValueError as err:
                    raise StoreError("duplicate_name", f"Einen Bereich „{full}“ gibt es bereits.") from err
                store.sub_areas[area_id] = {"parent_id": parent_id, "name": short}
            else:
                kwargs: dict[str, Any] = {}
                if entry is not None:
                    kwargs["name"] = short
                    self._ensure_area_name_free(short, area_id)
                if floor_id is not UNCHANGED:
                    self._check_floor(floor_id)
                    kwargs["floor_id"] = floor_id or None
                if kwargs:
                    # Mapping zuerst entfernen, damit der Event-Handler den
                    # neuen Namen nicht als Unterbereich-Umbenennung deutet
                    store.sub_areas.pop(area_id, None)
                    try:
                        areas.async_update(area_id, **kwargs)
                    except ValueError as err:
                        if entry is not None:
                            store.sub_areas[area_id] = entry
                        raise StoreError(
                            "duplicate_name", f"Einen Bereich „{short}“ gibt es bereits."
                        ) from err
                    if "floor_id" in kwargs:
                        for child_id, e in store.sub_areas.items():
                            if e["parent_id"] == area_id and areas.async_get_area(child_id):
                                areas.async_update(child_id, floor_id=kwargs["floor_id"])
            await store.async_save()

    def _check_floor(self, floor_id: str | None) -> None:
        if floor_id and fr.async_get(self._hass).async_get_floor(floor_id) is None:
            raise StoreError("not_found", "Die Etage wurde nicht gefunden.")

    # ------------------------------------------------------------------ Labels selbst

    def _normal_label(self, label_id: str) -> Any:
        """Label holen; Personen-Labels verwaltet der Abgleich, nicht der Nutzer."""
        if label_id in self.person_label_ids():
            raise StoreError(
                "protected", "Dieses Label gehört zu einer Person und wird automatisch verwaltet."
            )
        label = lr.async_get(self._hass).async_get_label(label_id)
        if label is None:
            raise StoreError("not_found", "Das Label wurde nicht gefunden.")
        return label

    async def async_create_label(
        self, name: str, icon: str | None, color: str | None, description: str | None = None
    ) -> str:
        """Label in HA anlegen."""
        name = self._clean_short_name(name)
        if lr.async_get(self._hass).async_get_label_by_name(name) is not None:
            raise StoreError("duplicate_name", f"Ein Label „{name}“ gibt es bereits.")
        try:
            label = lr.async_get(self._hass).async_create(
                name, icon=icon or None, color=color or None, description=description or None
            )
        except ValueError as err:
            raise StoreError("duplicate_name", f"Ein Label „{name}“ gibt es bereits.") from err
        return label.label_id

    async def async_update_label(
        self,
        label_id: str,
        name: str | None,
        icon: str | None,
        color: str | None,
        description: str | None = None,
    ) -> None:
        """Label umbenennen / Icon / Farbe / Beschreibung ändern. None = unverändert, "" = entfernen."""
        self._normal_label(label_id)
        labels = lr.async_get(self._hass)
        kwargs: dict[str, Any] = {}
        if name is not None:
            kwargs["name"] = self._clean_short_name(name)
            other = labels.async_get_label_by_name(kwargs["name"])
            if other is not None and other.label_id != label_id:
                raise StoreError("duplicate_name", f"Ein Label „{kwargs['name']}“ gibt es bereits.")
        if icon is not None:
            kwargs["icon"] = icon or None
        if color is not None:
            kwargs["color"] = color or None
        if description is not None:
            kwargs["description"] = description.strip() or None
        if not kwargs:
            return
        try:
            labels.async_update(label_id, **kwargs)
        except ValueError as err:
            raise StoreError(
                "duplicate_name", f"Ein Label „{kwargs.get('name')}“ gibt es bereits."
            ) from err

    async def async_delete_label(self, label_id: str) -> None:
        """Label in HA löschen. HA entfernt es dabei auch von allen Geräten/Entitäten."""
        self._normal_label(label_id)
        lr.async_get(self._hass).async_delete(label_id)

    # ------------------------------------------------------------------ Labels an Geräten

    async def async_set_device_labels(
        self, device_ids: list[str], add: list[str], remove: list[str]
    ) -> None:
        """Normale Labels an Geräten hinzufügen/entfernen.

        Personen-Labels sind tabu: Die verwaltet der Abgleich oben.
        """
        protected = self.person_label_ids()
        labels = lr.async_get(self._hass)
        for label_id in add:
            if label_id in protected or labels.async_get_label(label_id) is None:
                raise StoreError("not_found", "Das Label wurde nicht gefunden.")
        devices = dr.async_get(self._hass)
        if any(devices.async_get(d) is None for d in device_ids):
            raise StoreError("not_found", "Ein Gerät wurde nicht gefunden.")
        add_set = set(add)
        remove_set = set(remove) - protected
        for device_id in device_ids:
            device = devices.async_get(device_id)
            current = set(device.labels)
            new = (current - remove_set) | add_set
            if new != current:
                devices.async_update_device(device_id, labels=new)

    # ------------------------------------------------------------------ Gerätebereich

    async def async_set_device_area(self, device_ids: list[str], area_id: str | None) -> None:
        """Bereich von Geräten in HA setzen (None = kein Bereich)."""
        if area_id is not None and ar.async_get(self._hass).async_get_area(area_id) is None:
            raise StoreError("not_found", "Der Bereich wurde nicht gefunden.")
        devices = dr.async_get(self._hass)
        missing = [d for d in device_ids if devices.async_get(d) is None]
        if missing:
            raise StoreError("not_found", "Ein Gerät wurde nicht gefunden.")
        for device_id in device_ids:
            devices.async_update_device(device_id, area_id=area_id)
