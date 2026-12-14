"""Bearbeitet Entitäten, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.3, 3.3)."""

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Final

from ...framework.conflict_guard import ConflictGuard
from ...framework.error import ErrorNotFound, ErrorRelation
from ...framework.item import MemberKey
from ...framework.notifier import Notifier
from ...framework.service import Service
from ...framework.sync import Sync
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from ..info.info import Info
from ..info.info_overridden import InfoOverridden
from ..label.item_label__save_load_adapter import SaveLoadAdapterLabel
from .item_entity__member_key import EntityMemberKey
from .item_entity__save_load_adapter import SaveLoadAdapterEntity, conflict_key

_KEY: Final = EntityMemberKey


class ServiceEntity(Service):
    """Panel-Befehle und HA-Ereignisse für Entitäten; ``entity_id`` ist immer die sichtbare ID.

    Bei Mehrfachauswahl eine Work für alle; Befehle verlangen Entitäten, die
    es in HA gibt (``ErrorNotFound``).
    """

    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_entity: SaveLoadAdapterEntity,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_label: SaveLoadAdapterLabel,
                 conflict_guard: ConflictGuard,
                 notifier: Notifier,
                 now: Callable[[], datetime]) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         notify_updated=notify_updated)
        self._now: Final[Callable[[], datetime]] = now
        self._save_load_adapter_entity: Final[SaveLoadAdapterEntity] = save_load_adapter_entity
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_label: Final[SaveLoadAdapterLabel] = save_load_adapter_label
        self._conflict_guard: Final[ConflictGuard] = conflict_guard
        self._notifier: Final[Notifier] = notifier

    async def move(self,
                   entity_ids: list[str],
                   device_id: str) -> None:
        """An ein Gerät hängen und festhalten (2.3.5).

        Landet eine Entität dort, wo sie nach der Regel ohnehin wäre
        (Original-Gerät bzw. dessen Ziel beim Zusammenfassen), wird sie nur
        losgelassen; das Gerät setzt dann ``SyncEntity``.
        """
        async def work() -> None:
            self._check_target(device_id)
            for entity in self._save_load_adapter_entity.load_by_entity_ids(entity_ids):
                if device_id == self._natural_device_id(entity.home_device_id):
                    entity.set(_KEY.DEVICE_PINNED,
                               False)
                else:
                    entity.set_info(_KEY.DEVICE_ID,
                                    device_id)
                    entity.set(_KEY.DEVICE_PINNED,
                               True)
                self._save_load_adapter_entity.save(entity)
        await self._run(work)

    async def set_category(self,
                           entity_ids: list[str],
                           category: str | None) -> None:
        """Kategorie setzen (2.3.4); bleibt wie das Gerät gegen die Integration bestehen (3.14.3)."""
        async def work() -> None:
            for entity in self._save_load_adapter_entity.load_by_entity_ids(entity_ids):
                entity.set_category(category)
                self._save_load_adapter_entity.save(entity)
        await self._run(work)

    async def set_labels(self,
                         entity_ids: list[str],
                         add: frozenset[str],
                         remove: frozenset[str]) -> None:
        """Normale Labels ergänzen und entfernen; gepflegte Labels bleiben geschützt."""
        async def work() -> None:
            self._check_labels(add)
            managed = frozenset(label.id for label in self._save_load_adapter_label.load_managed())
            for entity in self._save_load_adapter_entity.load_by_entity_ids(entity_ids):
                entity.add_labels(add)
                entity.remove_labels(remove - managed)
                self._save_load_adapter_entity.save(entity)
        await self._run(work)

    async def handle_removed(self) -> None:
        """Eine Entität wurde in HA gelöscht.

        HA nennt dann nur noch die sichtbare ID; unsere Datei kennt die
        Registry-ID. Deshalb bekommt jede Entität mit Eintrag bei uns, die in
        HA fehlt, ``deleted_at``; ohne Eintrag bei uns passiert nichts, auch
        keine Syncs.
        """
        async def work() -> bool:
            now = self._now()
            changed = False
            for entity in self._save_load_adapter_entity.load_all():
                if not entity.exists and entity.get(_KEY.DELETED_AT) is None:
                    entity.mark_deleted(now)
                    self._save_load_adapter_entity.save(entity)
                    changed = True
            return changed
        await self._run_if_changed(work)

    async def handle_returned(self, entity_id: str) -> None:
        """Entität mit derselben Registry-ID wieder in HA: unsere Daten gelten wieder.

        Die Integration hat sie neu angelegt, deshalb danach Soll gegen Ist (3.14.3).
        """
        async def work() -> None:
            [entity] = self._save_load_adapter_entity.load_by_entity_ids([entity_id])
            if entity.get(_KEY.DELETED_AT) is not None:
                entity.restore()
                self._save_load_adapter_entity.save(entity)
            self._save_load_adapter_entity.apply_overridden(entity)
        await self._run(work)

    async def handle_info_changed(self,
                                  entity_id: str,
                                  keys: list[MemberKey[Info]]) -> None:
        """Die Integration hat Gerät oder Kategorie der Entität in HA geändert.

        Wie bei Geräten (2.1.5, 3.14.2): Nur überschriebene Werte zählen, und
        nur wenn HA nicht schon unseren Sollwert zeigt. Bei ``True`` von
        ``ConflictGuard.register`` wird der neue Wert das Original und der
        Sollwert geht zurück nach HA, auch wenn das Original gleich bleibt
        (Soll gegen Ist, 3.14.3); sonst bleibt der fremde Wert stehen. Ohne
        Änderung (meist das Echo unseres eigenen Schreibens) keine Syncs.
        """
        async def work() -> bool:
            [entity] = self._save_load_adapter_entity.load_by_entity_ids([entity_id])
            external: dict[MemberKey[Info], str | None] = {}
            for key in keys:
                info = entity.get(key)
                value = self._save_load_adapter_entity.ha_info(entity.id,
                                                               key)
                if isinstance(info, InfoOverridden) and value != info.value:
                    external[key] = value
            if not external:
                return False
            target_key = conflict_key(entity.id)
            was_given_up = self._conflict_guard.is_given_up(target_key)
            if not self._conflict_guard.register(target_key):
                if not was_given_up:
                    self._notifier.notify(f"device_manager_conflict_{target_key}",
                                          "Device Manager: Entität wird ständig zurückgesetzt",
                                          f"Entität „{entity.display_name or entity_id}“ wird ständig von außen "
                                          "zurückgesetzt – steuert noch ein anderes Werkzeug diese Werte? Der "
                                          "Device Manager überschreibt sie bis zum nächsten Neustart nicht mehr.")
                return False
            for key, value in external.items():
                entity.accept_external_info(key,
                                            value)
            self._save_load_adapter_entity.save(entity)
            self._save_load_adapter_entity.apply_overridden(entity)
            return True
        await self._run_if_changed(work)

    async def apply_all_overridden(self) -> None:
        """Nach dem Start einmal Soll gegen Ist für alle Entitäten (3.14.3).

        Integrationen setzen ihre Werte, bevor unsere Listener laufen.
        """
        async def work() -> None:
            for entity in self._save_load_adapter_entity.load_all():
                self._save_load_adapter_entity.apply_overridden(entity)
        await self._run(work)

    async def discard_expired(self) -> None:
        """Daten aller in HA gelöschten Entitäten mit abgelaufener Frist endgültig entfernen."""
        async def work() -> None:
            now = self._now()
            for entity in self._save_load_adapter_entity.load_all():
                if not entity.exists and entity.is_expired(now):
                    self._save_load_adapter_entity.discard(entity)
        await self._run(work)

    def _check_target(self, device_id: str) -> None:
        """Zielgerät muss es in HA geben und darf nicht selbst zusammengefasst sein."""
        if not self._save_load_adapter_device.exists(device_id):
            raise ErrorNotFound(code="not_found",
                                message=f"Gerät {device_id} gibt es nicht")
        device = self._save_load_adapter_device.load(device_id)
        if not device.exists:
            raise ErrorNotFound(code="not_found",
                                message=f"Gerät {device_id} gibt es in HA nicht")
        if device.is_merged:
            raise ErrorRelation(code="merged",
                                message="Das Zielgerät ist selbst zusammengefasst.")

    def _natural_device_id(self, home_id: str | None) -> str | None:
        """Gerät nach der Regel: Ziel des Original-Geräts beim Zusammenfassen, sonst das Original."""
        if home_id is None or not self._save_load_adapter_device.exists(home_id):
            return home_id
        merged_into_id = self._save_load_adapter_device.load(home_id).get(DeviceMemberKey.MERGED_INTO_ID)
        return home_id if merged_into_id is None else merged_into_id

    def _check_labels(self, label_ids: frozenset[str]) -> None:
        """Nur normale Labels, die es gibt; gepflegte gelten als nicht vorhanden (wie heute)."""
        for label_id in label_ids:
            if (not self._save_load_adapter_label.exists(label_id)
                    or self._save_load_adapter_label.load(label_id).is_managed):
                raise ErrorNotFound(code="not_found",
                                    message=f"Label {label_id} gibt es nicht")
