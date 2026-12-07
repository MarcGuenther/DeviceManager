"""Geräte und Entitäten in HA überschreiben (Ersatz für die Integration „Device Tools“).

Die Sollwerte stehen in store.overrides (Aufbau siehe store.empty_overrides):
  devices[device_id].attrs        Hersteller, Modell, … des Geräts
  devices[device_id].merge_from   Geräte, deren Entitäten hierher gehören
                                  (auch solche, die später neu dazukommen)
  entities[registry_id]           device_id und/oder entity_category einer Entität

Ablauf (nur wenn overrides["active"] true ist):
  1. Abgleich: Für jedes Ziel werden die Sollwerte gesetzt. Vor dem ersten
     Überschreiben wird der bisherige Wert als Original gespeichert
     (overrides["originals"]).
  2. Wache: Ändert jemand anderes (meist die Integration, der das Gerät gehört)
     einen gesteuerten Wert, wird dessen neuer Wert zum Original und unser
     Sollwert sofort wieder gesetzt. Eigene Änderungen erkennt man daran, dass
     danach Ist = Soll gilt – dann ist nichts zu tun.
  3. Freigabe: Wird ein Sollwert entfernt (oder alles abgeschaltet), kommt das
     gespeicherte Original zurück.

Vorrang bei Entitäten: eigener Eintrag in entities vor Zusammenführen.

Schutz vor einem Hin und Her mit einem anderen Werkzeug, das dieselben Werte
steuert (z. B. Device Tools): Wird ein Ziel innerhalb kurzer Zeit zu oft
zurückgesetzt, gibt der Device Manager es auf und meldet das im Log.
Einschalten lässt sich die Mechanik nur, wenn Device Tools keine Einträge hat.

Alle Registry-Aufrufe von HA sind synchron (@callback); deshalb ist hier kein
Lock nötig. Nur das Speichern läuft verzögert im Hintergrund.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from typing import Any

from homeassistant.const import EntityCategory
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.start import async_at_started

from .const import DEVICE_ATTRIBUTES, ENTITY_ATTRIBUTES
from .store import DeviceManagerStore, StoreError
from .util import change_row, device_name, device_ref, is_own_device, plain_value

_LOGGER = logging.getLogger(__name__)

# Hin-und-her-Schutz: mehr als FIGHT_LIMIT Wiederherstellungen eines Ziels
# innerhalb von FIGHT_WINDOW Sekunden → aufgeben
FIGHT_LIMIT = 5
FIGHT_WINDOW = 30.0
SAVE_DELAY = 2.0


def _to_registry(key: str, value: Any) -> Any:
    """Gespeicherten Wert (Text) in den Typ der Registry umwandeln."""
    if value is None:
        return None
    if key == "entity_category":
        return EntityCategory(value)
    if key == "entry_type":
        return dr.DeviceEntryType(value)
    return value


class OverrideEngine:
    """Wendet store.overrides auf die Registries von HA an und hält sie aktuell."""

    def __init__(self, hass: HomeAssistant, store: DeviceManagerStore) -> None:
        self._hass = hass
        self._store = store
        self._started = False
        self._save_pending: Callable[[], None] | None = None
        # Ziele, die wir wegen Hin und Her aufgegeben haben: {"entity:<id>" | "device:<id>"}
        self.given_up: set[str] = set()
        self._fights: dict[str, list[float]] = {}

    # ------------------------------------------------------------------ Kurzzugriffe

    @property
    def _ov(self) -> dict[str, Any]:
        return self._store.overrides

    @property
    def active(self) -> bool:
        return bool(self._ov["active"])

    def _originals(self, kind: str, target: str) -> dict[str, Any]:
        """Gemerkte Originalwerte eines Ziels (Eintrag wird bei Bedarf angelegt)."""
        return self._ov["originals"][kind].setdefault(target, {})

    def _require_active(self) -> None:
        """Bearbeiten über die Mechanik geht nur, wenn sie eingeschaltet ist."""
        if not self.active:
            raise StoreError(
                "overrides_inactive",
                "Das Überschreiben ist aus – erst in der ⇄-Übersicht einschalten.",
            )

    # ------------------------------------------------------------------ Start, Events

    @callback
    def async_start(self) -> list:
        bus = self._hass.bus
        unsubs = [
            bus.async_listen(er.EVENT_ENTITY_REGISTRY_UPDATED, self._on_entity_event),
            bus.async_listen(dr.EVENT_DEVICE_REGISTRY_UPDATED, self._on_device_event),
        ]

        @callback
        def _started(_hass: HomeAssistant) -> None:
            self._started = True
            self.async_absorb_own_devices()
            if self.active:
                self.async_reconcile_all()

        unsubs.append(async_at_started(self._hass, _started))
        unsubs.append(self._cancel_save)
        return unsubs

    @callback
    def _on_entity_event(self, event: Event) -> None:
        if not (self._started and self.active):
            return
        action = event.data.get("action")
        if action not in ("create", "update"):
            return
        entry = er.async_get(self._hass).async_get(event.data.get("entity_id", ""))
        if entry is None:
            return
        if action == "update":
            changes = event.data.get("changes") or {}
            if "entity_id" in changes and entry.id in self._ov["entities"]:
                # Umbenannt: nur den angezeigten Namen nachziehen
                self._ov["entities"][entry.id]["entity_id"] = entry.entity_id
                self._schedule_save()
            if not any(key in changes for key in ENTITY_ATTRIBUTES):
                return
        self._reconcile_entity(entry, external=True)

    @callback
    def _on_device_event(self, event: Event) -> None:
        if not (self._started and self.active):
            return
        if event.data.get("action") != "update":
            return
        device_id = event.data.get("device_id")
        if device_id not in self._ov["devices"]:
            return
        changes = event.data.get("changes") or {}
        if any(key in changes for key in DEVICE_ATTRIBUTES):
            self._reconcile_device(device_id, external=True)

    # ------------------------------------------------------------------ Sollwerte

    def desired_entity(self, entry: er.RegistryEntry) -> dict[str, Any]:
        """Sollwerte einer Entität (leer = nicht gesteuert)."""
        desired: dict[str, Any] = {}
        # Zusammenführen: maßgeblich ist das ursprüngliche Gerät der Entität
        home = self._home_device(entry)
        if home:
            for target_id, device in self._ov["devices"].items():
                if home in (device.get("merge_from") or []):
                    desired["device_id"] = target_id
        own = self._ov["entities"].get(entry.id) or {}
        for key in ENTITY_ATTRIBUTES:
            if key in own:
                desired[key] = own[key]
        # Ziel-Gerät muss es geben
        if desired.get("device_id") and dr.async_get(self._hass).async_get(desired["device_id"]) is None:
            del desired["device_id"]
        return desired

    def desired_device(self, device_id: str) -> dict[str, Any]:
        attrs = dict((self._ov["devices"].get(device_id) or {}).get("attrs") or {})
        via = attrs.get("via_device_id")
        if via is not None and (via == device_id or dr.async_get(self._hass).async_get(via) is None):
            del attrs["via_device_id"]
        return {k: v for k, v in attrs.items() if k in DEVICE_ATTRIBUTES}

    # ------------------------------------------------------------------ Abgleich

    @callback
    def async_reconcile_all(self) -> None:
        """Alle Ziele abgleichen (beim Start und nach dem Einschalten)."""
        ent_reg = er.async_get(self._hass)
        for device_id in list(self._ov["devices"]):
            self._reconcile_device(device_id, external=False)
        # Entitäten: eigene Einträge, alles mit gespeichertem Original und alle
        # Entitäten der Quellgeräte beim Zusammenführen
        ids = set(self._ov["entities"]) | set(self._ov["originals"]["entities"])
        for device in self._ov["devices"].values():
            for source in device.get("merge_from") or []:
                ids.update(e.id for e in er.async_entries_for_device(ent_reg, source, include_disabled_entities=True))
        for registry_id in ids:
            if (entry := ent_reg.async_get(registry_id)) is not None:
                self._reconcile_entity(entry, external=False)

    @callback
    def _reconcile_entity(self, entry: er.RegistryEntry, external: bool) -> None:
        """Sollwerte einer Entität anwenden (external = Anlass ist eine fremde Änderung)."""
        self._reconcile(
            "entities",
            entry.id,
            entry,
            self.desired_entity(entry),
            external,
            label=entry.entity_id,
            write=lambda updates: er.async_get(self._hass).async_update_entity(
                entry.entity_id, **updates
            ),
        )

    @callback
    def _reconcile_device(self, device_id: str, external: bool) -> None:
        """Sollwerte eines Geräts anwenden (external = Anlass ist eine fremde Änderung)."""
        device = dr.async_get(self._hass).async_get(device_id)
        if device is None:
            return  # z. B. selbst angelegtes Gerät, das noch nicht neu angelegt ist
        self._reconcile(
            "devices",
            device_id,
            device,
            self.desired_device(device_id),
            external,
            label=f"Gerät {device_name(device) or device_id}",
            write=lambda updates: dr.async_get(self._hass).async_update_device(
                device_id, **updates
            ),
        )

    @callback
    def _reconcile(
        self,
        kind: str,
        target_id: str,
        target: Any,
        desired: dict[str, Any],
        external: bool,
        label: str,
        write: Callable[[dict[str, Any]], Any],
    ) -> None:
        """Ein Ziel (Entität oder Gerät) auf seine Sollwerte bringen.

        kind: "entities" oder "devices" (Bereich in overrides["originals"]),
        target: Registry-Eintrag mit den Ist-Werten, write: schreibt Änderungen
        in die Registry, label: Bezeichnung fürs Log.
        """
        all_originals = self._ov["originals"][kind]
        if not desired and target_id not in all_originals:
            return  # nicht gesteuert
        key_id = f"{'entity' if kind == 'entities' else 'device'}:{target_id}"
        if key_id in self.given_up:
            return
        originals = self._originals(kind, target_id)
        updates: dict[str, Any] = {}
        for key, value in desired.items():
            current = plain_value(getattr(target, key, None))
            if current == value:
                # Stimmt schon (oft unsere eigene Änderung). Ist kein Original
                # bekannt, nichts merken – sonst stünde der Sollwert als Original da.
                continue
            if external or key not in originals:
                # Erstes Überschreiben oder fremde Änderung: Ist-Wert ist das Original
                originals[key] = current
            updates[key] = value
        # Nicht mehr gesteuerte Werte zurückgeben
        for key in [k for k in originals if k not in desired]:
            original = originals.pop(key)
            if plain_value(getattr(target, key, None)) != original:
                updates[key] = original
        if not originals:
            all_originals.pop(target_id, None)
        self._schedule_save()
        if not updates:
            return
        if external and self._fighting(key_id):
            _LOGGER.warning(
                "Device Manager: %s wird ständig von außen zurückgesetzt – gebe auf "
                "(steuert noch ein anderes Werkzeug, z. B. Device Tools, diese Werte?)",
                label,
            )
            return
        try:
            write({k: _to_registry(k, v) for k, v in updates.items()})
        except (HomeAssistantError, ValueError) as err:
            _LOGGER.warning("Device Manager: %s konnte nicht geändert werden: %s", label, err)

    def _fighting(self, key_id: str) -> bool:
        """Zählt fremde Rücksetzungen; True = zu viele → Ziel aufgeben."""
        now = time.monotonic()
        hits = [t for t in self._fights.get(key_id, []) if now - t < FIGHT_WINDOW]
        hits.append(now)
        self._fights[key_id] = hits
        if len(hits) > FIGHT_LIMIT:
            self.given_up.add(key_id)
            return True
        return False

    # ------------------------------------------------------------------ Bearbeiten

    async def async_update_device_info(
        self, device_id: str, key: str, value: str | None, reset: bool = False
    ) -> None:
        """Name oder Geräteinformation ändern (Dialog „Geräteinformation“).

        Name: in HA der eigene Name (wie Umbenennen in HA); leer oder reset =
              wieder der Name der Integration. Bei eigenen Geräten ist der
              Gerätename selbst unserer (leer = unverändert).
        Übrige Informationen (Hersteller, Modell, …): gehören der Integration
              und würden von ihr zurückgesetzt – deshalb als Sollwert
              (siehe async_set_device_attr).
        """
        if key != "name":
            await self.async_set_device_attr(device_id, key, value, reset=reset)
            return
        dev_reg = dr.async_get(self._hass)
        device = dev_reg.async_get(device_id)
        if device is None:
            raise StoreError("not_found", "Das Gerät gibt es nicht mehr.")
        if is_own_device(device):
            if value and not reset:
                dev_reg.async_update_device(device_id, name=value, name_by_user=None)
            return
        if reset or value == device.name:
            value = None
        dev_reg.async_update_device(device_id, name_by_user=value)

    async def async_set_device_attr(
        self, device_id: str, key: str, value: Any, reset: bool = False
    ) -> None:
        """Eine Geräte-Eigenschaft (Hersteller, Modell, …) überschreiben.

        reset=True oder Wert = Original: eigenen Sollwert entfernen, das
        Original kommt zurück. Sonst wird der Sollwert gespeichert und sofort
        gesetzt (das Original merkt sich der Abgleich).
        """
        if key not in DEVICE_ATTRIBUTES:
            raise StoreError("invalid_key", f"„{key}“ lässt sich nicht überschreiben.")
        dev_reg = dr.async_get(self._hass)
        device = dev_reg.async_get(device_id)
        if device is None:
            raise StoreError("not_found", "Das Gerät gibt es nicht mehr.")
        if is_own_device(device):
            # Eigenes Gerät: Wert direkt setzen (es gibt kein Original, das zurückkäme).
            # Ein evtl. noch vorhandener Sollwert würde ihn sonst zurückdrehen.
            rec = self._ov["devices"].get(device_id) or {}
            (rec.get("attrs") or {}).pop(key, None)
            self._ov["originals"]["devices"].get(device_id, {}).pop(key, None)
            if not reset:
                dev_reg.async_update_device(device_id, **{key: _to_registry(key, value)})
            await self._async_save_now()
            return
        self._require_active()
        attrs = (self._ov["devices"].get(device_id) or {}).get("attrs") or {}
        # Original: gemerkt, sonst (noch nicht überschrieben) der aktuelle Wert
        stored = self._ov["originals"]["devices"].get(device_id, {})
        if key in stored:
            original = stored[key]
        elif key not in attrs:
            original = plain_value(getattr(device, key, None))
        else:
            original = object()  # unbekannt → nie gleich
        if reset or value == original:
            attrs.pop(key, None)
        else:
            self._device_rec(device_id).setdefault("attrs", {})[key] = value
        self._reconcile_device(device_id, external=False)
        # Leeren Eintrag wieder entfernen (Originale sind dann schon zurückgeschrieben)
        self._drop_empty_rec(device_id)
        await self._async_save_now()

    async def async_set_entity_device(self, entity_ids: list[str], device_id: str) -> None:
        """Eine oder mehrere Entitäten einem anderen Gerät zuordnen (Ziehen im Baum).

        Landet eine dabei wieder dort, wo sie ohne eigenen Eintrag ohnehin wäre
        (ursprüngliches Gerät bzw. Ziel einer Zusammenführung), wird der eigene
        Sollwert entfernt – das Original kommt zurück. Sonst wird er gesetzt.
        Gespeichert wird einmal am Ende.
        """
        self._require_active()
        ent_reg = er.async_get(self._hass)
        entries = [ent_reg.async_get(entity_id) for entity_id in entity_ids]
        if any(entry is None for entry in entries):
            raise StoreError("not_found", "Eine Entität gibt es nicht mehr.")
        if dr.async_get(self._hass).async_get(device_id) is None:
            raise StoreError("not_found", "Das Gerät gibt es nicht mehr.")
        for entry in entries:
            self._move_entity(entry, device_id)
        await self._async_save_now()

    @callback
    def _move_entity(self, entry: er.RegistryEntry, device_id: str) -> None:
        """Sollwert device_id einer Entität setzen bzw. entfernen und anwenden."""
        items = self._ov["entities"]
        item = items.get(entry.id) or {}
        # Wohin gehörte sie ohne eigenen device_id-Eintrag?
        without = {k: v for k, v in item.items() if k != "device_id"}
        items[entry.id] = without
        natural = self.desired_entity(entry).get("device_id") or self._home_device(entry)
        if device_id == natural:
            item = without
        else:
            item = {**without, "device_id": device_id, "entity_id": entry.entity_id}
            item.setdefault("source", "device_manager")
        self._set_entity_item(entry.id, item)
        self._reconcile_entity(entry, external=False)

    def _home_device(self, entry: er.RegistryEntry) -> str | None:
        """Ursprüngliches Gerät einer Entität: gemerktes Original, sonst das aktuelle."""
        stored = self._ov["originals"]["entities"].get(entry.id, {})
        return stored["device_id"] if "device_id" in stored else entry.device_id

    def _set_entity_item(self, registry_id: str, item: dict[str, Any]) -> None:
        """Eintrag einer Entität speichern – oder entfernen, wenn er nichts mehr steuert."""
        if any(k in item for k in ENTITY_ATTRIBUTES):
            self._ov["entities"][registry_id] = item
        else:
            self._ov["entities"].pop(registry_id, None)

    def _release_from_merges(self, source_id: str) -> None:
        """Gerät aus allen Zusammenführungen lösen (leer gewordene Einträge entfallen)."""
        for target_id, rec in list(self._ov["devices"].items()):
            if source_id in (rec.get("merge_from") or []):
                rec["merge_from"] = [s for s in rec["merge_from"] if s != source_id]
                self._drop_empty_rec(target_id)

    def merge_sources(self) -> dict[str, str]:
        """Zusammengefasste (leere) Geräte: {Quellgerät: Zielgerät}."""
        return {
            source: target_id
            for target_id, rec in self._ov["devices"].items()
            for source in rec.get("merge_from") or []
        }

    def _device_rec(self, device_id: str) -> dict[str, Any]:
        """Eintrag eines Geräts in overrides["devices"] holen bzw. anlegen."""
        rec = self._ov["devices"].get(device_id)
        if rec is None:
            device = dr.async_get(self._hass).async_get(device_id)
            rec = self._ov["devices"][device_id] = {
                "name": device_name(device),
                "custom": False,
                "attrs": {},
                "merge_from": [],
                "source": "device_manager",
            }
        return rec

    def _drop_empty_rec(self, device_id: str) -> None:
        """Eintrag eines Geräts entfernen, wenn er nichts mehr steuert."""
        rec = self._ov["devices"].get(device_id)
        if rec is not None and not rec.get("attrs") and not rec.get("merge_from") and not rec.get("custom"):
            self._ov["devices"].pop(device_id, None)

    async def async_merge_devices(self, source_ids: list[str], target_id: str) -> None:
        """Geräte zusammenfassen: alle Entitäten der Quellgeräte gehören künftig
        zum Zielgerät – auch solche, die deren Integration später neu anlegt.

        Die Quellgeräte bleiben in HA leer bestehen (eine Integration würde sie
        sonst neu anlegen); der Device Manager blendet sie im Baum aus. Waren
        schon Geräte in eine Quelle zusammengefasst, wandern sie mit zum Ziel.
        Entitäten, die per eigenem Eintrag auf eine Quelle sollten, sollen nun
        aufs Ziel.
        """
        self._require_active()
        dev_reg = dr.async_get(self._hass)
        if dev_reg.async_get(target_id) is None:
            raise StoreError("not_found", "Das Zielgerät gibt es nicht mehr.")
        if target_id in self.merge_sources():
            raise StoreError("merged", "Das Zielgerät ist selbst zusammengefasst.")
        devices = self._ov["devices"]
        moved: set[str] = set()
        for source in source_ids:
            if source == target_id or dev_reg.async_get(source) is None:
                continue
            moved.add(source)
            # Aus einer bisherigen Zusammenfassung lösen
            self._release_from_merges(source)
            # In die Quelle zusammengefasste Geräte gehen mit
            rec = devices.get(source)
            if rec is not None and rec.get("merge_from"):
                moved.update(rec["merge_from"])
                rec["merge_from"] = []
                self._drop_empty_rec(source)
        if not moved:
            return
        target = self._device_rec(target_id)
        target["merge_from"] = sorted(set(target.get("merge_from") or []) | moved)
        # Eigene Einträge, die auf eine Quelle zeigen, aufs Ziel umbiegen
        ent_reg = er.async_get(self._hass)
        for registry_id, item in list(self._ov["entities"].items()):
            if item.get("device_id") in moved:
                entry = ent_reg.async_get(registry_id)
                if entry is not None:
                    self._move_entity(entry, target_id)
                else:
                    item["device_id"] = target_id
        self.async_reconcile_all()
        await self._async_save_now()

    async def async_unmerge_device(self, source_id: str) -> None:
        """Zusammenfassung lösen: die Entitäten kehren zum Quellgerät zurück."""
        self._require_active()
        self._release_from_merges(source_id)
        self.async_reconcile_all()
        await self._async_save_now()

    async def async_delete_own_device(self, device_id: str) -> None:
        """Eigenes Gerät löschen (nur vom Device Manager angelegte).

        Entitäten, die hierher verschoben oder zusammengeführt wurden, kehren
        zu ihrem ursprünglichen Gerät zurück; erst danach wird das Gerät in HA
        entfernt (sonst würde HA die Entitäten vom Gerät lösen). Hängt eine
        Entität dran, deren ursprüngliches Gerät unbekannt ist, wird nichts
        geändert.
        """
        dev_reg = dr.async_get(self._hass)
        ent_reg = er.async_get(self._hass)
        device = dev_reg.async_get(device_id)
        if device is None:
            raise StoreError("not_found", "Das Gerät gibt es nicht mehr.")
        if not is_own_device(device):
            raise StoreError("not_own", "Nur eigene Geräte des Device Managers lassen sich löschen.")
        ov = self._ov
        stuck = []
        for entry in er.async_entries_for_device(ent_reg, device_id, include_disabled_entities=True):
            home = (ov["originals"]["entities"].get(entry.id) or {}).get("device_id")
            if not home or home == device_id or dev_reg.async_get(home) is None:
                stuck.append(entry.entity_id)
        if stuck:
            raise StoreError(
                "has_entities",
                f"{len(stuck)} Entität(en) ohne bekanntes ursprüngliches Gerät hängen an diesem "
                "Gerät – erst auf ein anderes Gerät ziehen.",
            )
        # Eigene Zuordnungen auf dieses Gerät entfernen
        for registry_id, item in list(ov["entities"].items()):
            if item.get("device_id") == device_id:
                del item["device_id"]
                self._set_entity_item(registry_id, item)
        # Eintrag des Geräts (samt Zusammenführungen hierher) entfernen und es
        # aus Zusammenführungen in andere Geräte lösen
        ov["devices"].pop(device_id, None)
        ov["originals"]["devices"].pop(device_id, None)
        self._release_from_merges(device_id)
        # Entitäten zurückgeben (schreibt die gemerkten Originale zurück). Ist die
        # Mechanik aus, hängt nichts mehr dran (Originale sind schon zurück).
        if self.active:
            self.async_reconcile_all()
        dev_reg.async_remove_device(device_id)
        self._store.forget_device(device_id)
        await self._async_save_now()

    @callback
    def async_absorb_own_devices(self) -> None:
        """Sollwerte eigener Geräte fest ins Gerät übernehmen.

        Beim Umstieg von Device Tools hat der Device Manager eigene Geräte
        angelegt; deren übrige Eigenschaften (z. B. Hardware-Version,
        Seriennummer) standen danach als Überschreibung da. Eigene Geräte
        brauchen das nicht: Die Werte werden direkt gesetzt, Sollwerte und
        gemerkte Originale entfallen (sonst kämen beim Ausschalten die leeren
        Originale zurück). Zusammenführungen bleiben erhalten.
        """
        dev_reg = dr.async_get(self._hass)
        changed = False
        for device_id, rec in list(self._ov["devices"].items()):
            device = dev_reg.async_get(device_id)
            if device is None or not is_own_device(device):
                continue
            desired = self.desired_device(device_id)
            updates = {
                key: _to_registry(key, value)
                for key, value in desired.items()
                if plain_value(getattr(device, key, None)) != value
            }
            if updates:
                try:
                    dev_reg.async_update_device(device_id, **updates)
                except (HomeAssistantError, ValueError) as err:
                    _LOGGER.warning("Device Manager: Gerät %s nicht übernommen: %s", device_id, err)
                    continue
            if rec.get("attrs") or device_id in self._ov["originals"]["devices"]:
                rec["attrs"] = {}
                self._ov["originals"]["devices"].pop(device_id, None)
                changed = True
            if not rec.get("merge_from") and not rec.get("custom"):
                self._ov["devices"].pop(device_id, None)
                changed = True
        if changed:
            self._schedule_save()

    # ------------------------------------------------------------------ Ein/Aus

    async def async_set_active(self, active: bool, device_tools_entries: int) -> None:
        """Mechanik ein- oder ausschalten.

        Ein:  nur ohne Device-Tools-Einträge. Vorher werden Sollwerte entfernt,
              die schon dem aktuellen (= ursprünglichen) Wert entsprechen.
        Aus:  alle Originale zurückschreiben.
        """
        if active == self.active:
            return
        if active:
            if device_tools_entries:
                raise StoreError(
                    "device_tools_active",
                    "Erst die Einträge von Device Tools entfernen – sonst setzen sich "
                    "beide gegenseitig zurück.",
                )
            self.async_absorb_own_devices()
            self._prune()
            self.given_up.clear()
            self._fights.clear()
            self._ov["active"] = True
            self.async_reconcile_all()
        else:
            self.async_release_all()
            self._ov["active"] = False
        await self._async_save_now()

    @callback
    def async_release_all(self) -> None:
        """Alle gespeicherten Originale zurückschreiben und vergessen."""
        ent_reg = er.async_get(self._hass)
        dev_reg = dr.async_get(self._hass)
        for registry_id, originals in list(self._ov["originals"]["entities"].items()):
            if (entry := ent_reg.async_get(registry_id)) is not None and originals:
                try:
                    ent_reg.async_update_entity(
                        entry.entity_id, **{k: _to_registry(k, v) for k, v in originals.items()}
                    )
                except (HomeAssistantError, ValueError) as err:
                    _LOGGER.warning("Device Manager: %s nicht zurückgesetzt: %s", entry.entity_id, err)
        for device_id, originals in list(self._ov["originals"]["devices"].items()):
            if dev_reg.async_get(device_id) is not None and originals:
                try:
                    dev_reg.async_update_device(
                        device_id, **{k: _to_registry(k, v) for k, v in originals.items()}
                    )
                except (HomeAssistantError, ValueError) as err:
                    _LOGGER.warning("Device Manager: Gerät %s nicht zurückgesetzt: %s", device_id, err)
        self._ov["originals"] = {"devices": {}, "entities": {}}

    def _prune(self) -> None:
        """Sollwerte entfernen, die dem aktuellen Wert entsprechen (keine echte Änderung).

        Nur beim Einschalten sinnvoll: Dann ist Device Tools weg, und die
        Registry enthält die echten Originalwerte.
        """
        dev_reg = dr.async_get(self._hass)
        ent_reg = er.async_get(self._hass)
        for device_id, device in self._ov["devices"].items():
            entry = dev_reg.async_get(device_id)
            if entry is None:
                continue
            attrs = device.get("attrs") or {}
            for key in [k for k, v in attrs.items() if plain_value(getattr(entry, k, None)) == v]:
                del attrs[key]
        for registry_id in list(self._ov["entities"]):
            item = self._ov["entities"][registry_id]
            entry = ent_reg.async_get(registry_id)
            if entry is None:
                continue
            for key in [k for k in ENTITY_ATTRIBUTES if k in item and plain_value(getattr(entry, k)) == item[k]]:
                del item[key]
            self._set_entity_item(registry_id, item)

    # ------------------------------------------------------------------ Übersicht

    def overview(self) -> dict[str, Any]:
        """Alle eigenen Sollwerte mit Original und aktuellem Wert (für die ⇄-Übersicht).

        Je Gerät: Eigenschaften, eigene zugeordnete Entitäten, Zusammenführungen
        samt der Entitäten, die dadurch hierher gehören. Dazu Entitäten mit
        eigenem Eintrag, deren Ziel kein gespeichertes Gerät ist (z. B. nur
        Entitätskategorie geändert).
        """
        dev_reg = dr.async_get(self._hass)
        ent_reg = er.async_get(self._hass)
        ov = self._ov
        orig_dev = ov["originals"]["devices"]
        orig_ent = ov["originals"]["entities"]
        names: dict[str, dict[str, Any]] = {}

        def note(device_id: Any) -> None:
            if isinstance(device_id, str) and device_id not in names:
                names[device_id] = device_ref(dev_reg.async_get(device_id))

        def entity_row(entry: er.RegistryEntry | None, registry_id: str, key: str, desired: Any) -> dict[str, Any]:
            stored = orig_ent.get(registry_id, {})
            current = plain_value(getattr(entry, key)) if entry else None
            row = {
                "registry_id": registry_id,
                "entity_id": entry.entity_id if entry else (ov["entities"].get(registry_id) or {}).get("entity_id"),
                "name": (entry.name or entry.original_name) if entry else None,
                "exists": entry is not None,
                **change_row(key, desired, current, stored, original_known=False),
            }
            if key == "device_id":
                for value in (desired, current, stored.get(key)):
                    note(value)
            return row

        devices: list[dict[str, Any]] = []
        shown_entities: set[str] = set()
        # Geräte: eigene Einträge – plus jedes Ziel verschobener Entitäten und
        # jedes eigene Gerät, auch ohne eigenen Eintrag (z. B. im Device Manager
        # neu angelegt, noch ohne Entitäten)
        device_recs: dict[str, dict[str, Any]] = dict(ov["devices"])
        for item in ov["entities"].values():
            target = item.get("device_id")
            if isinstance(target, str) and target not in device_recs:
                d = dev_reg.async_get(target)
                device_recs[target] = {"name": device_name(d)}
        for d in dev_reg.devices.values():
            if d.id not in device_recs and is_own_device(d):
                device_recs[d.id] = {"name": device_name(d)}
        for device_id, rec in device_recs.items():
            note(device_id)
            device = dev_reg.async_get(device_id)
            stored = orig_dev.get(device_id, {})
            changes = []
            for key, desired in (rec.get("attrs") or {}).items():
                current = plain_value(getattr(device, key, None)) if device else None
                if key == "via_device_id":
                    for value in (desired, current, stored.get(key)):
                        note(value)
                changes.append(change_row(key, desired, current, stored, original_known=False))
            # Entitäten mit eigenem Eintrag, die auf dieses Gerät sollen
            entities = []
            for registry_id, item in ov["entities"].items():
                if item.get("device_id") == device_id:
                    entities.append(entity_row(ent_reg.async_get(registry_id), registry_id, "device_id", device_id))
                    shown_entities.add(registry_id)
            # Zusammenführen: Entitäten, deren ursprüngliches Gerät eine Quelle ist
            merged = []
            sources = rec.get("merge_from") or []
            for source in sources:
                note(source)
            if sources:
                candidates = {
                    rid for rid, o in orig_ent.items() if o.get("device_id") in sources
                }
                for source in sources:
                    candidates.update(
                        e.id for e in er.async_entries_for_device(ent_reg, source, include_disabled_entities=True)
                    )
                for registry_id in sorted(candidates):
                    if registry_id in ov["entities"]:
                        continue  # eigener Eintrag hat Vorrang
                    row = entity_row(ent_reg.async_get(registry_id), registry_id, "device_id", device_id)
                    row["source_device_id"] = orig_ent.get(registry_id, {}).get("device_id") or row["current"]
                    note(row["source_device_id"])
                    merged.append(row)
            devices.append(
                {
                    "device_id": device_id,
                    "name": rec.get("name"),
                    "exists": device is not None,
                    "own": device is not None and is_own_device(device),
                    "custom": bool(rec.get("custom")),
                    "changes": changes,
                    "entities": entities,
                    "sources": sources,
                    "merged": merged,
                }
            )

        # Übrige Entitäten (z. B. nur Kategorie geändert oder Ziel ohne Geräte-Eintrag)
        entities_other = []
        for registry_id, item in ov["entities"].items():
            entry = ent_reg.async_get(registry_id)
            changes = [
                entity_row(entry, registry_id, key, item[key])
                for key in ENTITY_ATTRIBUTES
                if key in item and not (key == "device_id" and registry_id in shown_entities)
            ]
            if changes:
                entities_other.append(
                    {
                        "registry_id": registry_id,
                        "entity_id": changes[0]["entity_id"],
                        "name": changes[0]["name"],
                        "exists": entry is not None,
                        "changes": changes,
                    }
                )

        devices.sort(key=lambda d: (names.get(d["device_id"], {}).get("name") or d["name"] or "").casefold())
        # Leere Geräte: in ein anderes zusammengefasst (im Baum ausgeblendet)
        empty = []
        for source, target_id in self.merge_sources().items():
            note(source)
            note(target_id)
            empty.append({"device_id": source, "target_id": target_id})
        empty.sort(key=lambda d: (names.get(d["device_id"], {}).get("name") or "").casefold())
        return {
            "status": self.status(),
            "devices": devices,
            "empty": empty,
            "entities": entities_other,
            "names": names,
        }

    # ------------------------------------------------------------------ Status, Speichern

    def status(self) -> dict[str, Any]:
        ov = self._ov
        return {
            "active": self.active,
            "devices": len(ov["devices"]),
            "entities": len(ov["entities"]),
            "merges": sum(1 for d in ov["devices"].values() if d.get("merge_from")),
            "originals": len(ov["originals"]["devices"]) + len(ov["originals"]["entities"]),
            "given_up": sorted(self.given_up),
        }

    @callback
    def _schedule_save(self) -> None:
        """Originale verzögert speichern (viele Änderungen = ein Schreibvorgang)."""
        if self._save_pending is not None:
            return

        @callback
        def _run(_now: Any) -> None:
            self._save_pending = None
            self._hass.async_create_task(self._store.async_save(fire_event=False))

        self._save_pending = async_call_later(self._hass, SAVE_DELAY, _run)

    async def _async_save_now(self) -> None:
        """Sofort speichern (ein noch geplantes verzögertes Speichern entfällt)."""
        self._cancel_save()
        await self._store.async_save()

    @callback
    def _cancel_save(self) -> None:
        if self._save_pending is not None:
            self._save_pending()
            self._save_pending = None
