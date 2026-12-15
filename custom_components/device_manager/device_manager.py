"""Erzeugt alle dauerhaften Objekte und verbindet sie (Class Scheme.md, 3.12).
Composition Root: Dependency Injection von Hand, ohne Container (C#: Objekte in ``Program.cs`` selbst
verbinden). ``start()`` baut alles in fester Reihenfolge, jede Stufe bekommt die Objekte der vorherigen.
Behalten werden nur Datei, Apis (für die Befehle) und ``ListenerSystem`` (zum Abmelden; es hält die
übrigen Listener). Nur mit HA prüfbar (Testebene 3).
"""

import asyncio
from collections.abc import Callable
from datetime import timedelta
from typing import Final, TypedDict

from homeassistant.core import CoreState, HomeAssistant, callback
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import floor_registry as fr
from homeassistant.helpers import label_registry as lr
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.loader import Integration, async_get_integration, async_get_integrations
from homeassistant.util import dt as dt_util

from .const import DOMAIN, EVENT_UPDATED
from .framework.api import Api
from .framework.conflict_guard import ConflictGuard
from .framework.ha.entity_registry_ha import EntityRegistryHa
from .framework.ha.event_bus_ha import EventBusHa
from .framework.listener import ListenerSystem
from .framework.notifier.notifier_ha import NotifierHa
from .framework.source import MigrationVersion2, SourceFile
from .framework.source.store_source_file import StoreSourceFile
from .framework.sync import Sync
from .items.area import SaveLoadAdapterArea, SaveLoadAdapterSubArea
from .items.area.item_area__api import ApiArea
from .items.area.item_area__listener import ListenerArea
from .items.area.item_area__service import ServiceArea
from .items.area.item_area__sync import SyncArea
from .items.category import SaveLoadAdapterCategory
from .items.category.item_category__api import ApiCategory
from .items.category.item_category__service import ServiceCategory
from .items.device import SaveLoadAdapterDevice
from .items.device.item_device__api import ApiDevice
from .items.device.item_device__listener import ListenerDevice
from .items.device.item_device__service import ServiceDevice
from .items.entity import SaveLoadAdapterEntity
from .items.entity.item_entity__api import ApiEntity
from .items.entity.item_entity__listener import ListenerEntity
from .items.entity.item_entity__service import ServiceEntity
from .items.entity.item_entity__sync import SyncEntity
from .items.floor import SaveLoadAdapterFloor
from .items.floor.item_floor__api import ApiFloor
from .items.floor.item_floor__listener import ListenerFloor
from .items.floor.item_floor__service import ServiceFloor
from .items.label import SaveLoadAdapterLabel
from .items.label.item_label__api import ApiLabel
from .items.label.item_label__listener import ListenerLabel
from .items.label.item_label__service import ServiceLabel
from .items.label.item_label__sync import SyncLabel
from .items.person import SaveLoadAdapterPerson
from .items.person.item_person__api import ApiPerson
from .items.person.item_person__listener import ListenerPerson
from .items.person.item_person__service import ServicePerson
from .items.person.item_person__sync import SyncPerson
from .items.settings import SaveLoadAdapterSettings
from .items.settings.item_settings__api import ApiSettings
from .items.settings.item_settings__service import ServiceSettings
from .panel.api_panel import ApiPanel
from .panel.service_panel import ServicePanel


class _Frame(TypedDict):
    """Was jeder Service für seinen Rahmen bekommt, für alle dieselben Objekte (Class Scheme.md, 1.9, 1.11)."""

    # member
    # region
    lock: asyncio.Lock
    syncs: tuple[Sync, ...]
    notify_updated: Callable[[], None]
    # endregion


class DeviceManager:
    """Erzeugt alle dauerhaften Objekte und verbindet sie (Class Scheme.md, 3.12)."""

    # member
    # region
    API_KINDS: Final[tuple[type[Api], ...]] = (ApiDevice,
                                               ApiEntity,
                                               ApiCategory,
                                               ApiArea,
                                               ApiFloor,
                                               ApiLabel,
                                               ApiPerson,
                                               ApiSettings,
                                               ApiPanel)
    """Alle Api-Klassen; ihre ``@command``-Methoden sind die Befehle des Panels (3.10)."""
    _CONFLICT_LIMIT: Final = 5
    """So viele fremde Änderungen an einem Ziel sind im Zeitfenster erlaubt (3.14.2)."""
    _CONFLICT_WINDOW_SECONDS: Final = 30.0
    """Länge dieses Zeitfensters."""
    _MAINTENANCE_INTERVAL: Final = timedelta(days=1)
    """Abstand zwischen zwei Wartungsläufen."""
    # endregion

    # new
    # region
    def __init__(self, *, hass: HomeAssistant, config_entry_id: str) -> None:
        """``hass`` ist das laufende Home Assistant.
        ``config_entry_id`` ist unser Integrationseintrag, an ihm hängen eigene Geräte (3.2).
        """
        self._hass: Final[HomeAssistant] = hass
        self._config_entry_id: Final[str] = config_entry_id
        migration = MigrationVersion2(device_registry=dr.async_get(hass), area_registry=ar.async_get(hass))
        self._source_file: Final[SourceFile] = SourceFile(store=StoreSourceFile(hass=hass, migration=migration))
        self._apis: tuple[Api, ...] = ()
        self._listener_system: ListenerSystem | None = None
    # endregion

    # methods
    # region
    def api[T: Api](self, kind: type[T]) -> T:
        """Die laufende Api der Klasse ``kind``; vor ``start()`` gibt es keine (``KeyError``)."""
        for api in self._apis:
            if isinstance(api, kind): return api
        raise KeyError(f"{kind.__name__} gibt es nicht; start() schon aufgerufen?")

    async def start(self) -> None:
        """Datei laden, alle Objekte bauen, Listener starten; beim ersten Start Standardkategorien anlegen."""
        hass = self._hass
        create_task = hass.async_create_task

        # 1. Quellen
        await self._source_file.load()
        source_file = self._source_file
        device_registry = dr.async_get(hass)
        notifier = NotifierHa(hass=hass)
        conflict_guard = ConflictGuard(limit=self._CONFLICT_LIMIT, window_seconds=self._CONFLICT_WINDOW_SECONDS)
        version = (await async_get_integration(hass, DOMAIN)).version

        # 2. SaveLoadAdapter
        device = SaveLoadAdapterDevice(device_registry=device_registry,
                                       config_entries=hass.config_entries,
                                       config_entry_id=self._config_entry_id,
                                       source_file=source_file,
                                       conflict_guard=conflict_guard)
        entity = SaveLoadAdapterEntity(entity_registry=EntityRegistryHa(hass=hass),
                                       source_file=source_file,
                                       conflict_guard=conflict_guard)
        category = SaveLoadAdapterCategory(source_file=source_file)
        area = SaveLoadAdapterArea(area_registry=ar.async_get(hass))
        sub_area = SaveLoadAdapterSubArea(source_file=source_file)
        floor = SaveLoadAdapterFloor(floor_registry=fr.async_get(hass))
        label = SaveLoadAdapterLabel(label_registry=lr.async_get(hass), source_file=source_file)
        person = SaveLoadAdapterPerson(states=hass.states,
                                       is_started=lambda: hass.state is CoreState.running,
                                       source_file=source_file)
        settings = SaveLoadAdapterSettings(source_file=source_file)

        # 3. Syncs (Reihenfolge zählt, 1.11), ein Lock für alle Services (1.9)
        syncs = (SyncEntity(save_load_adapter_entity=entity,
                            save_load_adapter_device=device,
                            conflict_guard=conflict_guard),
                 SyncPerson(save_load_adapter_person=person, save_load_adapter_device=device),
                 SyncArea(save_load_adapter_area=area,
                          save_load_adapter_sub_area=sub_area,
                          save_load_adapter_device=device,
                          save_load_adapter_settings=settings),
                 SyncLabel(save_load_adapter_label=label,
                           save_load_adapter_device=device,
                           save_load_adapter_person=person,
                           save_load_adapter_category=category,
                           save_load_adapter_sub_area=sub_area,
                           save_load_adapter_settings=settings))
        lock = asyncio.Lock()
        frame: _Frame = {"lock": lock, "syncs": syncs, "notify_updated": self._notify_updated}

        # 4. Services
        service_device = ServiceDevice(**frame,
                                       save_load_adapter_device=device,
                                       save_load_adapter_entity=entity,
                                       save_load_adapter_area=area,
                                       save_load_adapter_sub_area=sub_area,
                                       save_load_adapter_category=category,
                                       save_load_adapter_person=person,
                                       save_load_adapter_label=label,
                                       conflict_guard=conflict_guard,
                                       notifier=notifier,
                                       now=dt_util.utcnow)
        service_entity = ServiceEntity(**frame,
                                       save_load_adapter_entity=entity,
                                       save_load_adapter_device=device,
                                       save_load_adapter_label=label,
                                       conflict_guard=conflict_guard,
                                       notifier=notifier,
                                       now=dt_util.utcnow)
        service_category = ServiceCategory(**frame,
                                           save_load_adapter_category=category,
                                           save_load_adapter_device=device)
        service_area = ServiceArea(**frame,
                                   save_load_adapter_area=area,
                                   save_load_adapter_sub_area=sub_area,
                                   save_load_adapter_floor=floor,
                                   save_load_adapter_device=device,
                                   save_load_adapter_settings=settings)
        service_floor = ServiceFloor(**frame, save_load_adapter_floor=floor)
        service_label = ServiceLabel(**frame,
                                     save_load_adapter_label=label,
                                     save_load_adapter_person=person,
                                     save_load_adapter_category=category,
                                     save_load_adapter_sub_area=sub_area,
                                     notifier=notifier)
        service_person = ServicePerson(**frame, save_load_adapter_person=person, save_load_adapter_device=device)
        service_settings = ServiceSettings(**frame,
                                           save_load_adapter_settings=settings,
                                           save_load_adapter_sub_area=sub_area,
                                           save_load_adapter_label=label,
                                           save_load_adapter_device=device,
                                           save_load_adapter_area=area)
        service_panel = ServicePanel(lock=lock,
                                     save_load_adapter_device=device,
                                     save_load_adapter_entity=entity,
                                     save_load_adapter_category=category,
                                     save_load_adapter_area=area,
                                     save_load_adapter_sub_area=sub_area,
                                     save_load_adapter_floor=floor,
                                     save_load_adapter_label=label,
                                     save_load_adapter_person=person,
                                     save_load_adapter_settings=settings,
                                     conflict_guard=conflict_guard,
                                     version=version,
                                     integration_names=self._integration_names)

        # 5. Eingänge
        self._apis = (ApiDevice(service_device=service_device),
                      ApiEntity(service_entity=service_entity),
                      ApiCategory(service_category=service_category),
                      ApiArea(service_area=service_area),
                      ApiFloor(service_floor=service_floor),
                      ApiLabel(service_label=service_label),
                      ApiPerson(service_person=service_person),
                      ApiSettings(service_settings=service_settings),
                      ApiPanel(service_panel=service_panel))
        bus = EventBusHa(hass=hass)
        listeners = (ListenerDevice(create_task=create_task, bus=bus, service_device=service_device),
                     ListenerEntity(create_task=create_task, bus=bus, service_entity=service_entity),
                     ListenerArea(create_task=create_task, bus=bus, service_area=service_area),
                     ListenerFloor(create_task=create_task, bus=bus, service_floor=service_floor),
                     ListenerPerson(create_task=create_task, bus=bus, service_person=service_person),
                     ListenerLabel(create_task=create_task, bus=bus, service_label=service_label))
        self._listener_system = ListenerSystem(create_task=create_task,
                                               listen_started=self._listen_started,
                                               listen_daily=self._listen_daily,
                                               started=(service_device.apply_all_overridden,
                                                        service_entity.apply_all_overridden),
                                               maintenance=(service_device.discard_expired,
                                                            service_entity.discard_expired),
                                               listeners=listeners)

        # 6. Listener starten; die übrigen startet ListenerSystem, sobald HA fertig ist (3.11)
        self._listener_system.start()

        # 7. Erster Start (2.4.1)
        if not category.load_all():
            await service_category.create_defaults()

    async def stop(self) -> None:
        """Listener abmelden, dann ausstehende Änderungen sofort schreiben."""
        if self._listener_system is not None:
            self._listener_system.stop()
            self._listener_system = None
        self._apis = ()
        await self._source_file.flush()

    def _notify_updated(self) -> None:
        """Alle offenen Panels laden daraufhin neu."""
        self._hass.bus.async_fire(EVENT_UPDATED)

    async def _integration_names(self, domains: set[str]) -> dict[str, str]:
        """domain → Anzeigename; unbekannte Integrationen fehlen."""
        integrations = await async_get_integrations(self._hass, domains)
        return {domain: integration.name for domain, integration in integrations.items()
                if isinstance(integration, Integration)}

    def _listen_started(self, call: Callable[[], None]) -> Callable[[], None]:
        """``call``, sobald HA fertig gestartet ist (bei laufendem HA sofort); liefert die Abmelde-Funktion.
        Als ``@callback``, damit es in der Event-Loop läuft: Aus dem fremden Thread, den HA sonst nimmt,
        dürften wir keine Tasks anlegen.
        """
        @callback  # type: ignore[untyped-decorator]  # HA ist für mypy Any
        def started(_hass: HomeAssistant) -> None:
            call()
        unsubscribe: Callable[[], None] = async_at_started(self._hass, started)
        return unsubscribe

    def _listen_daily(self, call: Callable[[], None]) -> Callable[[], None]:
        """``call`` einmal am Tag; liefert die Abmelde-Funktion.
        Als ``@callback``, damit es in der Event-Loop läuft: Aus dem fremden Thread, den HA sonst nimmt,
        dürften wir keine Tasks anlegen.
        """
        @callback  # type: ignore[untyped-decorator]  # HA ist für mypy Any
        def daily(_now: object) -> None:
            call()
        unsubscribe: Callable[[], None] = async_track_time_interval(self._hass, daily, self._MAINTENANCE_INTERVAL)
        return unsubscribe
    # endregion
