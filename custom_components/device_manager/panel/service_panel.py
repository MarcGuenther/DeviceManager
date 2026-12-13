"""Alle Daten fürs Panel in einem Aufruf (Class Scheme.md, 3.3)."""

import asyncio
from collections.abc import Awaitable, Callable, Iterable
from typing import Final

from ..framework.conflict_guard import ConflictGuard
from ..framework.converter import JsonValueType
from ..framework.item import MemberKey
from ..framework.service import Service
from ..items.area.item_area__member_key import AreaMemberKey
from ..items.area.item_area__save_load_adapter import SaveLoadAdapterArea
from ..items.area.item_sub_area import ItemSubArea
from ..items.area.item_sub_area__member_key import SubAreaMemberKey
from ..items.area.item_sub_area__save_load_adapter import SaveLoadAdapterSubArea
from ..items.category.item_category import ItemCategory
from ..items.category.item_category__member_key import CategoryMemberKey
from ..items.category.item_category__save_load_adapter import SaveLoadAdapterCategory
from ..items.device.item_device import ItemDevice
from ..items.device.item_device__member_key import DeviceMemberKey
from ..items.device.item_device__save_load_adapter import SaveLoadAdapterDevice
from ..items.entity.item_entity import ItemEntity
from ..items.entity.item_entity__member_key import EntityMemberKey
from ..items.entity.item_entity__save_load_adapter import SaveLoadAdapterEntity
from ..items.floor.item_floor__member_key import FloorMemberKey
from ..items.floor.item_floor__save_load_adapter import SaveLoadAdapterFloor
from ..items.info.info import Info
from ..items.info.info_overridden import InfoOverridden
from ..items.label.item_label import ItemLabel
from ..items.label.item_label__enum_managed_label_kind import EnumManagedLabelKind
from ..items.label.item_label__member_key import LabelMemberKey
from ..items.label.item_label__save_load_adapter import SaveLoadAdapterLabel
from ..items.person.item_person__member_key import PersonMemberKey
from ..items.person.item_person__save_load_adapter import SaveLoadAdapterPerson
from ..items.settings.item_settings import ItemSettings
from ..items.settings.item_settings__api import settings_json
from ..items.settings.item_settings__enum_subarea_mode import EnumSubareaMode
from ..items.settings.item_settings__member_key import SettingsMemberKey
from ..items.settings.item_settings__save_load_adapter import SaveLoadAdapterSettings

NO_NAME: Final = "(ohne Namen)"
_SET: Final = SettingsMemberKey
_DEV: Final = DeviceMemberKey
_ENT: Final = EntityMemberKey
_CAT: Final = CategoryMemberKey
_SUB: Final = SubAreaMemberKey

type _Json = dict[str, JsonValueType]


class ServicePanel(Service):
    """Ändert nichts (C#: ViewModel-Builder); ``build()`` liest unter dem Lock, ohne Rahmen.

    Die Struktur ist die heutige von ``panel_data.py``, damit das Frontend
    bleibt. Ausnahme (2.2.3): Klappzustände (``collapsed``,
    ``unassigned_collapsed``) fehlen, sie liegen nur im Browser.
    """

    def __init__(self, *,
                 lock: asyncio.Lock,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_entity: SaveLoadAdapterEntity,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_area: SaveLoadAdapterArea,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 save_load_adapter_floor: SaveLoadAdapterFloor,
                 save_load_adapter_label: SaveLoadAdapterLabel,
                 save_load_adapter_person: SaveLoadAdapterPerson,
                 save_load_adapter_settings: SaveLoadAdapterSettings,
                 conflict_guard: ConflictGuard,
                 version: str,
                 integration_names: Callable[[set[str]], Awaitable[dict[str, str]]]) -> None:
        super().__init__(lock=lock,
                         syncs=(),
                         notify_updated=lambda: None)
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_entity: Final[SaveLoadAdapterEntity] = save_load_adapter_entity
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_area: Final[SaveLoadAdapterArea] = save_load_adapter_area
        self._save_load_adapter_sub_area: Final[SaveLoadAdapterSubArea] = save_load_adapter_sub_area
        self._save_load_adapter_floor: Final[SaveLoadAdapterFloor] = save_load_adapter_floor
        self._save_load_adapter_label: Final[SaveLoadAdapterLabel] = save_load_adapter_label
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
        self._save_load_adapter_settings: Final[SaveLoadAdapterSettings] = save_load_adapter_settings
        self._conflict_guard: Final[ConflictGuard] = conflict_guard
        self._version: Final[str] = version
        self._integration_names: Final[Callable[[set[str]], Awaitable[dict[str, str]]]] = integration_names

    async def build(self) -> _Json:
        """Kategorien, Geräte, Entitäten, Bereiche, Labels, Personen, Etagen, Einstellungen."""
        async with self._lock:
            settings = self._save_load_adapter_settings.load_main()
            labels = self._save_load_adapter_label.load_all()
            managed = frozenset(label.id for label in labels if label.is_managed)
            sub_areas = {sub_area.id: sub_area for sub_area in self._save_load_adapter_sub_area.load_all()}
            devices = [device for device in self._save_load_adapter_device.load_all() if device.exists]
            domains = {domain for device in devices if (domain := device.get(_DEV.INTEGRATION_ID)) is not None}
            names = await self._integration_names(domains) if domains else {}
            return {"version": self._version,
                    "categories": self._categories(settings),
                    "devices": [_device(device, managed, sub_areas, names) for device in devices],
                    "entities": [_entity(entity, managed)
                                 for entity in self._save_load_adapter_entity.load_all()
                                 if entity.exists and entity.get(_ENT.DEVICE_ID).value is not None],
                    "areas": self._areas(settings, sub_areas, labels),
                    "labels": [{"id": label.id,
                                "name": label.get(LabelMemberKey.NAME),
                                "icon": label.get(LabelMemberKey.ICON),
                                "color": label.get(LabelMemberKey.COLOR),
                                "description": label.get(LabelMemberKey.DESCRIPTION),
                                **_label_look(True, label.get(LabelMemberKey.COLOR))}
                               for label in labels if not label.is_managed],
                    "persons": self._persons(settings),
                    "floors": self._floors(),
                    "settings": settings_json(settings)}

    async def overview(self) -> _Json:
        """⇄-Übersicht im heutigen Format: alles, was der Device Manager in HA überschreibt.

        Je Gerät: überschriebene Infos, festgehaltene Entitäten, zusammengefasste
        Quellen samt der Entitäten, die dadurch hier hängen. Dazu Entitäten mit
        überschriebener Kategorie und die leeren (zusammengefassten) Geräte.
        Überschreiben ist immer an (3.14.3), ``status.active`` deshalb ``True``.
        """
        async with self._lock:
            devices = {device.id: device for device in self._save_load_adapter_device.load_all()}
            entities = self._save_load_adapter_entity.load_all()
            names: _Json = {}

            def note(device_id: str | None) -> None:
                if device_id is not None and device_id not in names:
                    device = devices.get(device_id)
                    names[device_id] = ({"name": device.display_name or NO_NAME, "exists": True}
                                        if device is not None and device.exists
                                        else {"name": None, "exists": False})

            sources: dict[str, list[str]] = {}
            for device in devices.values():
                target_id = device.get(_DEV.MERGED_INTO_ID)
                if target_id is not None:
                    sources.setdefault(target_id, []).append(device.id)
            pinned: dict[str, list[ItemEntity]] = {}
            merged: dict[str, list[ItemEntity]] = {}
            for entity in entities:
                device_id = entity.get(_ENT.DEVICE_ID).value
                if entity.get(_ENT.DEVICE_PINNED) and device_id is not None:
                    pinned.setdefault(device_id, []).append(entity)
                elif isinstance(entity.get(_ENT.DEVICE_ID), InfoOverridden) and device_id is not None:
                    merged.setdefault(device_id, []).append(entity)
            shown = [device for device in devices.values()
                     if device.is_own and device.exists
                     or device.id in sources or device.id in pinned
                     or any(isinstance(device.get(key), InfoOverridden) for key in _DEV.INFOS)]
            rows: list[JsonValueType] = []
            for device in sorted(shown, key=lambda item: item.display_name.casefold()):
                note(device.id)
                for source_id in sources.get(device.id, []):
                    note(source_id)
                merged_rows: list[JsonValueType] = []
                for entity in merged.get(device.id, []):
                    note(entity.home_device_id)
                    merged_rows.append({**self._entity_row(entity, _ENT.DEVICE_ID),
                                        "source_device_id": entity.home_device_id})
                pinned_rows: list[JsonValueType] = []
                for entity in pinned.get(device.id, []):
                    note(entity.home_device_id)
                    pinned_rows.append(self._entity_row(entity, _ENT.DEVICE_ID))
                rows.append({"device_id": device.id,
                             "name": device.display_name,
                             "exists": device.exists,
                             "own": device.is_own,
                             "custom": False,
                             "changes": [_change_row(key.name,
                                                     info,
                                                     self._save_load_adapter_device.ha_info(device.id, key))
                                         for key in _DEV.INFOS
                                         if isinstance(info := device.get(key), InfoOverridden)],
                             "entities": pinned_rows,
                             "sources": list[JsonValueType](sources.get(device.id, [])),
                             "merged": merged_rows})
            other: list[JsonValueType] = []
            for entity in entities:
                if isinstance(entity.get(_ENT.ENTITY_CATEGORY), InfoOverridden):
                    other.append({"registry_id": entity.id,
                                  "entity_id": entity.get(_ENT.ENTITY_ID) or None,
                                  "name": entity.display_name,
                                  "exists": entity.exists,
                                  "changes": [self._entity_row(entity, _ENT.ENTITY_CATEGORY)]})
            empty: list[JsonValueType] = []
            for target_id, source_ids in sources.items():
                note(target_id)
                for source_id in source_ids:
                    note(source_id)
                    empty.append({"device_id": source_id, "target_id": target_id})
            empty.sort(key=lambda row: _name_key(names, row))
            stored = [entity for entity in entities
                      if entity.get(_ENT.DEVICE_PINNED)
                      or any(isinstance(entity.get(key), InfoOverridden) for key in _ENT.INFOS)]
            overridden = sum(isinstance(item.get(key), InfoOverridden)
                             for item, keys in [*((device, _DEV.INFOS) for device in devices.values()),
                                                *((entity, _ENT.INFOS) for entity in entities)]
                             for key in keys)
            return {"status": {"active": True,
                               "devices": len(shown),
                               "entities": len(stored),
                               "merges": len(sources),
                               "originals": overridden,
                               "given_up": list[JsonValueType](sorted(self._conflict_guard.given_up))},
                    "devices": rows,
                    "empty": empty,
                    "entities": other,
                    "names": names}

    def _entity_row(self,
                    entity: ItemEntity,
                    key: MemberKey[Info]) -> _Json:
        """Eine überschriebene Eigenschaft einer Entität mit Soll, Ist (aus HA) und Original."""
        return {"registry_id": entity.id,
                "entity_id": entity.get(_ENT.ENTITY_ID) or None,
                "name": entity.display_name,
                "exists": entity.exists,
                **_change_row(key.name,
                              entity.get(key),
                              self._save_load_adapter_entity.ha_info(entity.id, key))}

    def _categories(self, settings: ItemSettings) -> list[JsonValueType]:
        """Baumreihenfolge (Eltern vor Kindern, Geschwister nach ``position``), Format wie heute.

        ``labeled`` = Häkchen „Als Label in HA“ samt Erben, auch wenn
        Kategorie-Labels aus sind.
        """
        categories = {category.id: category for category in self._save_load_adapter_category.load_all()}
        children: dict[str | None, list[ItemCategory]] = {}
        for category in categories.values():
            children.setdefault(category.get(_CAT.PARENT_ID), []).append(category)
        result: list[JsonValueType] = []

        def add(parent_id: str | None, ancestors: tuple[ItemCategory, ...]) -> None:
            for category in sorted(children.get(parent_id, []), key=lambda item: item.get(_CAT.POSITION)):
                labeled = category.effective_ha_label(ancestors=ancestors)
                color = category.effective_color(ancestors=ancestors,
                                                 default=settings.get(_SET.CATEGORY_COLOR))
                result.append({"id": category.id,
                               "name": category.get(_CAT.NAME),
                               "icon": category.get(_CAT.ICON),
                               "parent_id": category.get(_CAT.PARENT_ID),
                               "offer": {"areas": category.get(_CAT.OFFER_AREAS),
                                         "labels": category.get(_CAT.OFFER_LABELS),
                                         "persons": category.get(_CAT.OFFER_PERSONS)},
                               "ha_label": category.get(_CAT.HA_LABEL),
                               "color": category.get(_CAT.COLOR),
                               "labeled": labeled,
                               **_label_look(settings.get(_SET.CATEGORY_LABELS) and labeled, color)})
                add(category.id, (category, *ancestors))
        add(None, ())
        return result

    def _areas(self,
               settings: ItemSettings,
               sub_areas: dict[str, ItemSubArea],
               labels: list[ItemLabel]) -> list[JsonValueType]:
        """HA-Bereiche, dazu Unterbereiche ohne eigenen HA-Bereich (Label-Modus) als ``virtual``."""
        areas = {area.id: area for area in self._save_load_adapter_area.load_all()}
        by_ha_area = {sub_area.get(_SUB.HA_AREA_ID): sub_area for sub_area in sub_areas.values() if sub_area.is_area}
        label_mode = settings.get(_SET.SUBAREA_MODE) is EnumSubareaMode.LABEL
        default_color = settings.get(_SET.SUBAREA_COLOR)
        sub_area_labels = {label.get(LabelMemberKey.MANAGED_TARGET_ID): label.id
                           for label in labels
                           if label.get(LabelMemberKey.MANAGED_KIND) is EnumManagedLabelKind.SUB_AREA}
        result: list[JsonValueType] = []
        for area in areas.values():
            sub = by_ha_area.get(area.id)
            is_sub = sub is not None and sub.get(_SUB.PARENT_ID) in areas
            result.append({"id": area.id,
                           "name": area.get(AreaMemberKey.NAME),
                           "icon": area.get(AreaMemberKey.ICON),
                           "floor_id": area.get(AreaMemberKey.FLOOR_ID),
                           "parent_id": sub.get(_SUB.PARENT_ID) if sub is not None and is_sub else None,
                           "short_name": sub.get(_SUB.NAME) if sub is not None and is_sub else None,
                           "color": sub.get(_SUB.COLOR) if sub is not None and is_sub else None,
                           "virtual": False,
                           **_label_look(label_mode and is_sub,
                                         _sub_area_color(sub, default_color) if is_sub else None)})
        for sub in sub_areas.values():
            parent = areas.get(sub.get(_SUB.PARENT_ID))
            if sub.is_area or parent is None:
                continue
            result.append({"id": sub.id,
                           "name": sub.ha_base_name(parent_name=parent.get(AreaMemberKey.NAME),
                                                    mode=EnumSubareaMode.PREFIXED),
                           "icon": sub.get(_SUB.ICON),
                           "floor_id": parent.get(AreaMemberKey.FLOOR_ID),
                           "parent_id": parent.id,
                           "short_name": sub.get(_SUB.NAME),
                           "color": sub.get(_SUB.COLOR),
                           "virtual": True,
                           "label_id": sub_area_labels.get(sub.id),
                           **_label_look(label_mode, _sub_area_color(sub, default_color))})
        return result

    def _persons(self, settings: ItemSettings) -> list[JsonValueType]:
        """Personen aus HA mit Farbe und eigenem Icon von uns."""
        as_label = settings.get(_SET.PERSON_LABELS)
        return [{"id": person.id,
                 "name": person.get(PersonMemberKey.NAME),
                 "icon": person.display_icon,
                 "picture": person.get(PersonMemberKey.PICTURE),
                 "color": person.get(PersonMemberKey.COLOR),
                 "own_icon": person.get(PersonMemberKey.OWN_ICON),
                 **_label_look(as_label, person.get(PersonMemberKey.COLOR))}
                for person in self._save_load_adapter_person.load_all()]

    def _floors(self) -> list[JsonValueType]:
        """In HA-Reihenfolge: nach Ebene, dann Name."""
        floors = sorted(self._save_load_adapter_floor.load_all(),
                        key=lambda floor: (floor.get(FloorMemberKey.LEVEL) or 0,
                                           floor.get(FloorMemberKey.NAME).casefold()))
        return [{"id": floor.id,
                 "name": floor.get(FloorMemberKey.NAME),
                 "icon": floor.get(FloorMemberKey.ICON)}
                for floor in floors]


def _change_row(attr: str,
                info: Info,
                current: str | None) -> _Json:
    """Soll, Ist und Original einer Info; ohne eigenen Sollwert ist das Original der Wert selbst."""
    return {"attr": attr,
            "desired": info.value,
            "current": current,
            "original": info.reset().value,
            "original_known": True,
            "applied": current == info.value}


def _name_key(names: _Json, row: JsonValueType) -> str:
    """Sortierschlüssel einer Zeile nach dem Namen ihres Geräts."""
    device_id = row.get("device_id") if isinstance(row, dict) else None
    entry = names.get(device_id) if isinstance(device_id, str) else None
    name = entry.get("name") if isinstance(entry, dict) else None
    return name.casefold() if isinstance(name, str) else ""


def _label_look(as_label: bool, color: str | None) -> _Json:
    """Wird die Gruppe gerade als Label in HA abgebildet, und in welcher Farbe?"""
    return {"as_label": as_label,
            "label_color": color if as_label else None}


def _sorted(values: Iterable[str]) -> list[JsonValueType]:
    """Sortierte Texte als JSON-Liste."""
    return list[JsonValueType](sorted(values))


def _sub_area_color(sub_area: ItemSubArea | None, default: str | None) -> str | None:
    """Eigene Farbe, sonst Standard aus den Einstellungen."""
    own = None if sub_area is None else sub_area.get(_SUB.COLOR)
    return own or default


def _device(device: ItemDevice,
            managed: frozenset[str],
            sub_areas: dict[str, ItemSubArea],
            integration_names: dict[str, str]) -> _Json:
    """Ein Gerät; ``area_id`` ist ein Unterbereich ohne eigenen HA-Bereich, sonst der HA-Bereich."""
    sub_area = sub_areas.get(device.get(_DEV.SUB_AREA_ID) or "")
    area_id = sub_area.id if sub_area is not None and not sub_area.is_area else device.get(_DEV.AREA_ID)
    infos = {key.name: device.get(key) for key in _DEV.INFOS}
    domain = device.get(_DEV.INTEGRATION_ID)
    return {"id": device.id,
            "name": device.display_name or NO_NAME,
            "name_original": device.get(_DEV.NAME) or None,
            "renamed": bool(device.get(_DEV.NAME_BY_USER)),
            "own": device.is_own,
            "disabled": device.disabled,
            "merged_into": device.get(_DEV.MERGED_INTO_ID),
            "category_id": device.get(_DEV.CATEGORY_ID),
            "area_id": area_id,
            "labels": _sorted(device.get(_DEV.LABEL_IDS) - managed),
            "person_id": device.get(_DEV.PERSON_ID),
            "info": {name: info.value or None for name, info in infos.items()},
            "description": device.get(_DEV.DESCRIPTION),
            "via_device_id": device.get(_DEV.VIA_DEVICE_ID),
            "configuration_url": device.get(_DEV.CONFIGURATION_URL),
            "integration": domain,
            "integration_name": None if domain is None else integration_names.get(domain),
            "overridden": _sorted(name for name, info in infos.items() if isinstance(info, InfoOverridden)),
            "info_original": {name: info.original or None
                              for name, info in infos.items() if isinstance(info, InfoOverridden)}}


def _entity(entity: ItemEntity, managed: frozenset[str]) -> _Json:
    """Eine Entität mit Gerät; ``moved``/``moved_from``, wenn sie nicht am Original-Gerät hängt."""
    device_id = entity.get(_ENT.DEVICE_ID).value
    home_id = entity.home_device_id
    moved: _Json = {"moved": True, "moved_from": home_id} if home_id != device_id else {}
    return {**moved,
            "id": entity.get(_ENT.ENTITY_ID),
            "device_id": device_id,
            "name": entity.display_name,
            "icon": entity.display_icon,
            "category": entity.get(_ENT.ENTITY_CATEGORY).value,
            "disabled": entity.disabled,
            "hidden": entity.hidden,
            "labels": _sorted(entity.get(_ENT.LABEL_IDS) - managed)}
