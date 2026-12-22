"""Umstellung unserer Datei von Version 1 auf 2.
Altes JSON rein, neues JSON raus; ändert weder ``old_data`` noch HA.
Die Registries dienen nur zum Nachschlagen (``ha_name`` der Unterbereiche,
Geräte in Unterbereichen). Was der Device Manager nicht mehr selbst
auswertet, wandert unverändert in ``device_tools["overrides"]``: bei
``overrides.active`` = ``false`` der ganze Block, sonst alles außer den
umgewandelten Infos und Zusammenführungen. Nicht aktive Werte bleiben nur
aufbewahrt: Umgewandelt gälten sie sofort, und Device Tools und Device Manager
überschrieben sich gegenseitig.
"""

import copy
from typing import Final

from ..converter import JsonValueType
from ..ha import AreaRegistry, DeviceRegistry
from .enum_source_file_section import EnumSourceFileSection

type JsonObject = dict[str, JsonValueType]


class MigrationVersion2:
    """Umstellung unserer Datei von Version 1 auf 2."""

    # member
    # region
    _SETTINGS_ID: Final = "main"
    _DEVICE_TOOLS_ID: Final = "overrides"
    _DEFAULT_ICON: Final = "mdi:devices"
    """Wie ``DEFAULT_ICON`` der Kategorien; das Framework importiert keine Items."""
    _DEVICE_INFOS: Final = ("manufacturer", "model", "model_id", "sw_version", "hw_version", "serial_number")
    _ENTITY_INFOS: Final = ("device_id", "entity_category")
    _OFFERS: Final = {"areas": "offer_areas",
                      "labels": "offer_labels",
                      "persons": "offer_persons"}
    _MANAGED_KINDS: Final = {"person": "person",
                             "cat": "category",
                             "sub": "sub_area"}
    _CONVERTED_OVERRIDES: Final = ("devices", "entities", "originals")
    _CONVERTED_DEVICE_KEYS: Final = ("attrs", "merge_from")
    _AREA_MODES: Final = frozenset({"prefixed", "own_name"})
    _DEFAULT_MODE: Final = "prefixed"
    # endregion

    # new
    # region
    def __init__(self, *, device_registry: DeviceRegistry, area_registry: AreaRegistry) -> None:
        """Beide Registries werden nur gelesen: Name der HA-Bereiche, Bereich der Geräte."""
        self._device_registry: Final[DeviceRegistry] = device_registry
        self._area_registry: Final[AreaRegistry] = area_registry
    # endregion

    # methods
    # region
    def migrate(self, old_data: JsonObject) -> JsonObject:
        """Ganzen Dateiinhalt (Feld ``data``) von Version 1 in Version 2 umwandeln."""
        old = copy.deepcopy(old_data)
        overrides = _object(old.get("overrides"))
        active = overrides.get("active") is True
        categories = self._categories(old.get("categories"))
        sub_areas = self._sub_areas(old.get("sub_areas"))
        settings = _object(old.get("settings"))
        devices = self._devices(old,
                                category_ids=set(categories),
                                sub_areas=sub_areas,
                                mode=settings.get("subarea_mode", self._DEFAULT_MODE))
        entities: dict[str, JsonObject] = {}
        if active:
            self._add_device_overrides(devices, overrides)
            entities = self._entities(overrides)
        return {EnumSourceFileSection.DEVICES.value: _json(devices),
                EnumSourceFileSection.ENTITIES.value: _json(entities),
                EnumSourceFileSection.CATEGORIES.value: _json(categories),
                EnumSourceFileSection.PERSONS.value: _json(_persons(old)),
                EnumSourceFileSection.SUB_AREAS.value: _json(sub_areas),
                EnumSourceFileSection.MANAGED_LABELS.value: _json(self._managed_labels(old)),
                EnumSourceFileSection.SETTINGS.value: {self._SETTINGS_ID: settings} if settings else {},
                EnumSourceFileSection.DEVICE_TOOLS.value: self._device_tools(overrides, active)}

    def _sub_areas(self, raw: JsonValueType) -> dict[str, JsonObject]:
        """Alte Einträge ohne ``ha_area_id``: der Schlüssel ist der HA-Bereich."""
        sub_areas: dict[str, JsonObject] = {}
        for sub_id, old in _object(raw).items():
            if not isinstance(old, dict) or _text(old.get("parent_id")) is None:
                continue
            ha_area_id = _text(old.get("ha_area_id")) if "ha_area_id" in old else sub_id
            area = None if ha_area_id is None else self._area_registry.async_get_area(ha_area_id)
            sub_areas[sub_id] = {"parent_id": old["parent_id"],
                                 "name": _text(old.get("name")) or "",
                                 "icon": _text(old.get("icon")),
                                 "color": _text(old.get("color")),
                                 "ha_area_id": ha_area_id,
                                 "ha_name": None if area is None else area.name}
        return sub_areas

    def _devices(self,
                 old: JsonObject,
                 *,
                 category_ids: set[str],
                 sub_areas: dict[str, JsonObject],
                 mode: JsonValueType) -> dict[str, JsonObject]:
        """Zuordnungen je Gerät; der Unterbereich je nach Modus aus Datei oder Registry.
        Hat der Unterbereich einen HA-Bereich, ist ``sub_area_members`` veraltet und zählt nicht.
        """
        devices: dict[str, JsonObject] = {}
        for device_id, category_id in _texts(old.get("assignments")).items():
            if category_id in category_ids:
                devices.setdefault(device_id, {})["category_id"] = category_id
        for device_id, person_id in _texts(old.get("person_assignments")).items():
            devices.setdefault(device_id, {})["person_id"] = person_id
        for device_id, description in _texts(old.get("device_descriptions")).items():
            devices.setdefault(device_id, {})["description"] = description
        if mode in self._AREA_MODES:
            # Sonst verschöbe SyncArea beim ersten Lauf alle Geräte zurück in den Hauptbereich.
            by_ha_area = {entry["ha_area_id"]: sub_id for sub_id, entry in sub_areas.items()
                          if isinstance(entry["ha_area_id"], str)}
            for device in self._device_registry.devices:
                sub_id = None if device.area_id is None else by_ha_area.get(device.area_id)
                if sub_id is not None:
                    devices.setdefault(device.id, {})["sub_area_id"] = sub_id
        else:
            for device_id, sub_id in _texts(old.get("sub_area_members")).items():
                if sub_id in sub_areas:
                    devices.setdefault(device_id, {})["sub_area_id"] = sub_id
        return devices

    def _categories(self, raw: JsonValueType) -> dict[str, JsonObject]:
        """Liste → nach ID; ``position`` = Platz unter den Geschwistern."""
        old = [category for category in _list(raw)
               if isinstance(category, dict) and _text(category.get("id")) is not None]
        parents = _parents(old)
        positions: dict[str | None, int] = {}
        categories: dict[str, JsonObject] = {}
        for category in old:
            id = str(category["id"])
            parent_id = parents[id]
            position = positions.get(parent_id, 0)
            positions[parent_id] = position + 1
            entry: JsonObject = {"name": _text(category.get("name")) or "",
                                 "icon": _text(category.get("icon")) or self._DEFAULT_ICON,
                                 "position": position}
            if parent_id is not None:
                entry["parent_id"] = parent_id
            color = _text(category.get("color"))
            if color is not None:
                entry["color"] = color
            ha_label = category.get("ha_label")
            if isinstance(ha_label, bool):
                entry["ha_label"] = ha_label
            offer = _object(category.get("offer"))
            for view, key in self._OFFERS.items():
                value = offer.get(view)
                if isinstance(value, bool):
                    entry[key] = value
            categories[id] = entry
        return categories

    def _add_device_overrides(self, devices: dict[str, JsonObject], overrides: JsonObject) -> None:
        """Infos als Wert und Original; ``merge_from`` am Ziel → ``merged_into_id`` an der Quelle."""
        originals = _object(_object(overrides.get("originals")).get("devices"))
        for device_id, record in _object(overrides.get("devices")).items():
            if not isinstance(record, dict):
                continue
            infos = _infos(_object(record.get("attrs")), _object(originals.get(device_id)), self._DEVICE_INFOS)
            if infos:
                devices.setdefault(device_id, {}).update(infos)
            for source_id in _list(record.get("merge_from")):
                if isinstance(source_id, str):
                    devices.setdefault(source_id, {})["merged_into_id"] = device_id

    def _entities(self, overrides: JsonObject) -> dict[str, JsonObject]:
        """Eigenes Gerät gesetzt → ``device_pinned``."""
        originals = _object(_object(overrides.get("originals")).get("entities"))
        entities: dict[str, JsonObject] = {}
        for entity_id, record in _object(overrides.get("entities")).items():
            if not isinstance(record, dict):
                continue
            entry = _infos(record, _object(originals.get(entity_id)), self._ENTITY_INFOS)
            if "device_id" in entry:
                entry["device_pinned"] = True
            if entry:
                entities[entity_id] = entry
        return entities

    def _device_tools(self, overrides: JsonObject, active: bool) -> JsonObject:
        """Was der Device Manager nicht mehr auswertet, unverändert unter ``overrides``."""
        if not overrides: return {}
        if not active: return {self._DEVICE_TOOLS_ID: overrides}
        kept = _without(overrides, self._CONVERTED_OVERRIDES)
        devices: JsonObject = {}
        for device_id, record in _object(overrides.get("devices")).items():
            if not isinstance(record, dict):
                continue
            rest = _without(record, self._CONVERTED_DEVICE_KEYS)
            attrs = _without(_object(record.get("attrs")), self._DEVICE_INFOS)
            if attrs:
                rest["attrs"] = attrs
            if rest:
                devices[device_id] = rest
        entities: JsonObject = {}
        for entity_id, record in _object(overrides.get("entities")).items():
            rest = _without(_object(record), self._ENTITY_INFOS)
            if rest:
                entities[entity_id] = rest
        originals = _object(overrides.get("originals"))
        kept["devices"] = devices
        kept["entities"] = entities
        kept["originals"] = {"devices": _without_each(_object(originals.get("devices")), self._DEVICE_INFOS),
                             "entities": _without_each(_object(originals.get("entities")), self._ENTITY_INFOS)}
        return {self._DEVICE_TOOLS_ID: kept}

    def _managed_labels(self, old: JsonObject) -> dict[str, JsonObject]:
        """``"cat:lampen" = {label_id, created}`` → ``label_id = {managed_kind, managed_target_id, created}``.
        Ältere Dateien hatten die Personen-Labels in ``person_labels``.
        """
        raw = dict(_object(old.get("managed_labels")))
        for person_id, value in _object(old.get("person_labels")).items():
            raw.setdefault(f"person:{person_id}", value)
        labels: dict[str, JsonObject] = {}
        for key, value in raw.items():
            prefix, _, target_id = key.partition(":")
            kind = self._MANAGED_KINDS.get(prefix)
            record = _object(value)
            label_id = _text(record.get("label_id"))
            if kind is None or not target_id or label_id is None:
                continue
            labels[label_id] = {"managed_kind": kind,
                                "managed_target_id": target_id,
                                "created": record.get("created") is True}
        return labels
    # endregion


def _parents(categories: list[JsonObject]) -> dict[str, str | None]:
    """Unbekannte Eltern und Kreise → Hauptkategorie (wie heute ``_repair_tree``)."""
    parents = {str(category["id"]): _text(category.get("parent_id")) for category in categories}
    for id in parents:
        seen = {id}
        parent_id = parents[id]
        while parent_id is not None:
            if parent_id not in parents or parent_id in seen:
                parents[id] = None
                break
            seen.add(parent_id)
            parent_id = parents[parent_id]
    return parents


def _infos(desired: JsonObject, originals: JsonObject, keys: tuple[str, ...]) -> JsonObject:
    """Fehlt das Original, stimmte der Wert in HA schon (heute wird es dann nicht gemerkt)."""
    return {key: {"value": desired[key], "original": originals.get(key, desired[key])} for key in keys
            if key in desired}


def _persons(old: JsonObject) -> dict[str, JsonObject]:
    persons: dict[str, JsonObject] = {}
    for person_id, color in _texts(old.get("person_colors")).items():
        persons.setdefault(person_id, {})["color"] = color
    for person_id, icon in _texts(old.get("person_icons")).items():
        persons.setdefault(person_id, {})["own_icon"] = icon
    return persons


def _without(data: JsonObject, keys: tuple[str, ...]) -> JsonObject:
    return {key: value for key, value in data.items() if key not in keys}


def _without_each(data: JsonObject, keys: tuple[str, ...]) -> JsonObject:
    """``_without`` je Eintrag; leere Einträge fallen weg."""
    result: JsonObject = {}
    for id, entry in data.items():
        rest = _without(_object(entry), keys)
        if rest:
            result[id] = rest
    return result


def _json(entries: dict[str, JsonObject]) -> JsonObject:
    """``dict`` ist invariant: Abschnitt als ``JsonValueType`` zurückgeben."""
    return dict(entries)


def _object(value: JsonValueType) -> JsonObject:
    return value if isinstance(value, dict) else {}


def _list(value: JsonValueType) -> list[JsonValueType]:
    return value if isinstance(value, list) else []


def _text(value: JsonValueType) -> str | None:
    """Nicht leerer String, sonst ``None`` (heute: ``str(v) if v else None``)."""
    return value if isinstance(value, str) and value else None


def _texts(value: JsonValueType) -> dict[str, str]:
    """``{id: text}`` ohne leere Werte."""
    return {key: text for key, text in _object(value).items() if isinstance(text, str) and text}
