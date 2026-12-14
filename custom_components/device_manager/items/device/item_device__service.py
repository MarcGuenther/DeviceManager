"""Bearbeitet Geräte, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.1.5, 3.3)."""

import asyncio
from collections.abc import Callable
from datetime import datetime
from typing import Final

from ...framework.conflict_guard import ConflictGuard
from ...framework.error import ErrorNotFound, ErrorRelation, ErrorRule
from ...framework.item import MemberKey
from ...framework.notifier import Notifier
from ...framework.service import Service
from ...framework.sync import Sync
from ..area.item_area__save_load_adapter import SaveLoadAdapterArea
from ..area.item_sub_area import ItemSubArea
from ..area.item_sub_area__member_key import SubAreaMemberKey
from ..area.item_sub_area__save_load_adapter import SaveLoadAdapterSubArea
from ..category.item_category__save_load_adapter import SaveLoadAdapterCategory
from ..entity.item_entity import ItemEntity
from ..entity.item_entity__member_key import EntityMemberKey
from ..entity.item_entity__save_load_adapter import SaveLoadAdapterEntity
from ..info.info import Info
from ..info.info_overridden import InfoOverridden
from ..label.item_label__save_load_adapter import SaveLoadAdapterLabel
from ..person.item_person__save_load_adapter import SaveLoadAdapterPerson
from .item_device import ItemDevice
from .item_device__member_key import DeviceMemberKey
from .item_device__save_load_adapter import SaveLoadAdapterDevice, conflict_key

_KEY: Final = DeviceMemberKey
_INFO_KEYS: Final[dict[str, MemberKey[Info]]] = {key.name: key for key in _KEY.INFOS}
NAME_KEY: Final = _KEY.NAME.name
"""Schlüssel für den Namen in ``update_info`` (neben den Info-Schlüsseln)."""


class ServiceDevice(Service):
    """Panel-Befehle für ein oder mehrere Geräte; bei Mehrfachauswahl eine Work für alle.

    Alle Befehle verlangen Geräte, die es in HA gibt (``ErrorNotFound``).
    """

    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_entity: SaveLoadAdapterEntity,
                 save_load_adapter_area: SaveLoadAdapterArea,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_person: SaveLoadAdapterPerson,
                 save_load_adapter_label: SaveLoadAdapterLabel,
                 conflict_guard: ConflictGuard,
                 notifier: Notifier,
                 now: Callable[[], datetime]) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         notify_updated=notify_updated)
        self._now: Final[Callable[[], datetime]] = now
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_entity: Final[SaveLoadAdapterEntity] = save_load_adapter_entity
        self._save_load_adapter_area: Final[SaveLoadAdapterArea] = save_load_adapter_area
        self._save_load_adapter_sub_area: Final[SaveLoadAdapterSubArea] = save_load_adapter_sub_area
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
        self._save_load_adapter_label: Final[SaveLoadAdapterLabel] = save_load_adapter_label
        self._conflict_guard: Final[ConflictGuard] = conflict_guard
        self._notifier: Final[Notifier] = notifier

    async def assign_category(self,
                              device_ids: list[str],
                              category_id: str | None) -> None:
        """Kategorie setzen; ``None`` = „Nicht zugeordnet“."""
        async def work() -> None:
            self._check_category(category_id)
            for device in self._existing(device_ids):
                device.set(_KEY.CATEGORY_ID,
                           category_id)
                self._save_load_adapter_device.save(device)
        await self._run(work)

    async def assign_person(self,
                            device_ids: list[str],
                            person_id: str | None) -> None:
        """Besitzer setzen (ersetzt den bisherigen); ``None`` = „Ohne Person“."""
        async def work() -> None:
            self._check_person(person_id)
            for device in self._existing(device_ids):
                device.set(_KEY.PERSON_ID,
                           person_id)
                self._save_load_adapter_device.save(device)
        await self._run(work)

    async def set_area(self,
                       device_ids: list[str],
                       target: str | None) -> None:
        """Hauptbereich, Unterbereich oder ``None``; den HA-Bereich des Unterbereichs setzt ``SyncArea``."""
        async def work() -> None:
            area_id, sub_area_id = self._area_target(target)
            for device in self._existing(device_ids):
                device.set(_KEY.AREA_ID,
                           area_id)
                device.set(_KEY.SUB_AREA_ID,
                           sub_area_id)
                self._save_load_adapter_device.save(device)
        await self._run(work)

    async def set_labels(self,
                         device_ids: list[str],
                         add: frozenset[str],
                         remove: frozenset[str]) -> None:
        """Normale Labels anhängen und abnehmen; gepflegte anhängen → ``ErrorNotFound``, abnehmen wird übergangen."""
        async def work() -> None:
            self._set_labels(self._existing(device_ids),
                             add,
                             remove)
        await self._run(work)

    async def create_own(self, *,
                         name: str,
                         manufacturer: str | None,
                         model: str | None,
                         category_id: str | None,
                         area_id: str | None,
                         person_id: str | None,
                         label_id: str | None) -> ItemDevice:
        """Eigenes Gerät in HA, gleich zugeordnet; die Ziele werden vorher geprüft."""
        async def work() -> ItemDevice:
            self._check_category(category_id)
            self._check_person(person_id)
            area = self._area_target(area_id)
            labels = frozenset() if label_id is None else frozenset({label_id})
            self._check_labels(labels)
            device = self._save_load_adapter_device.create_own(name=name,
                                                               manufacturer=manufacturer,
                                                               model=model)
            device.set(_KEY.CATEGORY_ID,
                       category_id)
            device.set(_KEY.PERSON_ID,
                       person_id)
            device.set(_KEY.AREA_ID,
                       area[0])
            device.set(_KEY.SUB_AREA_ID,
                       area[1])
            device.add_labels(labels)
            self._save_load_adapter_device.save(device)
            return device
        return await self._run(work)

    async def delete(self, device_id: str) -> None:
        """Nur eigene Geräte; mit dem Gerät verschwinden auch unsere Daten dazu.

        Vorher kehren die Entitäten am Gerät zu ihrem Original-Gerät zurück,
        sonst löste HA sie beim Löschen vom Gerät. Hat eine kein Original-Gerät
        in HA, bleibt alles unverändert (``ErrorRelation("has_entities")``).
        In das Gerät zusammengefasste Geräte werden gelöst.
        """
        async def work() -> None:
            [device] = self._existing([device_id])
            if not device.can_delete:
                raise ErrorRule(code="not_own",
                                message="Nur eigene Geräte des Device Managers lassen sich löschen.")
            entities = self._save_load_adapter_entity.load_by_device(device_id)
            stuck = [entity for entity in entities if not self._has_other_home(entity, device_id)]
            if stuck:
                raise ErrorRelation(code="has_entities",
                                    message=f"{len(stuck)} Entität(en) ohne bekanntes ursprüngliches Gerät "
                                            "hängen an diesem Gerät – erst auf ein anderes Gerät ziehen.")
            for entity in entities:
                entity.reset_info(EntityMemberKey.DEVICE_ID)
                entity.set(EntityMemberKey.DEVICE_PINNED,
                           False)
                self._save_load_adapter_entity.save(entity)
            for source in self._save_load_adapter_device.load_by_merged_into(device_id):
                source.unmerge()
                self._save_load_adapter_device.save(source)
            self._save_load_adapter_device.remove(device)
            self._save_load_adapter_device.discard(device)
        await self._run(work)

    async def merge(self,
                    target_id: str,
                    source_ids: list[str]) -> None:
        """Quellen ins Ziel zusammenfassen; was schon in eine Quelle zusammengefasst war, wandert mit."""
        async def work() -> None:
            [target] = self._existing([target_id])
            if target.is_merged:
                raise ErrorRelation(code="merged",
                                    message="Das Zielgerät ist selbst zusammengefasst.")
            for source in self._existing([id for id in source_ids if id != target_id]):
                for child in self._save_load_adapter_device.load_by_merged_into(source.id):
                    child.merge_into(target_id)
                    self._save_load_adapter_device.save(child)
                source.merge_into(target_id)
                self._save_load_adapter_device.save(source)
        await self._run(work)

    async def unmerge(self, source_id: str) -> None:
        """Zusammenfassen aufheben; die Entitäten zieht ``SyncEntity`` zurück."""
        async def work() -> None:
            device = self._save_load_adapter_device.load(source_id)
            device.unmerge()
            self._save_load_adapter_device.save(device)
        await self._run(work)

    async def update_info(self,
                          device_id: str,
                          key: str,
                          value: str | None,
                          reset: bool) -> None:
        """``name`` oder eine Geräteinformation; ``reset`` = eigenen Wert entfernen.

        Name: eigenes Gerät → der Gerätename selbst (leer = unverändert),
        sonst ``name_by_user`` (leer oder gleich dem Namen = zurücksetzen).
        """
        async def work() -> None:
            [device] = self._existing([device_id])
            if key == NAME_KEY:
                _update_name(device,
                             value,
                             reset)
            elif key in _INFO_KEYS:
                if reset:
                    device.reset_info(_INFO_KEYS[key])
                else:
                    device.set_info(_INFO_KEYS[key],
                                    value)
            else:
                raise ErrorRule(code="key_invalid",
                                message=f"{key} lässt sich an einem Gerät nicht ändern")
            self._save_load_adapter_device.save(device)
        await self._run(work)

    async def set_description(self,
                              device_id: str,
                              description: str | None) -> None:
        """Nur in unserer Datei; leer = keine Beschreibung."""
        async def work() -> None:
            [device] = self._existing([device_id])
            device.set(_KEY.DESCRIPTION,
                       (description or "").strip() or None)
            self._save_load_adapter_device.save(device)
        await self._run(work)

    async def handle_removed(self, device_id: str) -> None:
        """Gerät in HA gelöscht: unsere Daten ``ItemDeletable.DELETED_KEEP_DAYS`` Tage behalten; ohne Daten nichts."""
        async def work() -> bool:
            if not self._save_load_adapter_device.exists(device_id):
                return False
            device = self._save_load_adapter_device.load(device_id)
            if device.exists:
                return False
            device.mark_deleted(self._now())
            self._save_load_adapter_device.save(device)
            return True
        await self._run_if_changed(work)

    async def handle_returned(self, device_id: str) -> None:
        """Gerät mit derselben ID wieder in HA: Kategorie, Besitzer usw. gelten wieder.

        Die Integration hat es neu angelegt, deshalb danach Soll gegen Ist (3.14.3).
        """
        async def work() -> None:
            device = self._save_load_adapter_device.load(device_id)
            if device.get(_KEY.DELETED_AT) is not None:
                device.restore()
                self._save_load_adapter_device.save(device)
            self._save_load_adapter_device.apply_overridden(device)
        await self._run(work)

    async def handle_info_changed(self,
                                  device_id: str,
                                  keys: list[MemberKey[Info]]) -> None:
        """Die Integration hat Geräteinformationen in HA geändert.

        Nur überschriebene Werte zählen, und nur wenn HA nicht schon unseren
        Sollwert zeigt (unsere eigene Änderung als Event). Dann erst
        ``ConflictGuard.register``: Bei ``True`` wird der neue Wert das
        Original und der Sollwert geht zurück nach HA, auch wenn das Original
        gleich bleibt (Soll gegen Ist, 3.14.3); ist das Gerät aufgegeben,
        bleibt der fremde Wert stehen und beim ersten Mal kommt eine
        Nachricht (3.14.2). Ohne Änderung (meist das Echo unseres eigenen
        Schreibens) keine Syncs.
        """
        async def work() -> bool:
            device = self._save_load_adapter_device.load(device_id)
            external: dict[MemberKey[Info], str | None] = {}
            for key in keys:
                info = device.get(key)
                value = self._save_load_adapter_device.ha_info(device_id,
                                                               key)
                if isinstance(info, InfoOverridden) and value != info.value:
                    external[key] = value
            if not external:
                return False
            target_key = conflict_key(device_id)
            was_given_up = self._conflict_guard.is_given_up(target_key)
            if not self._conflict_guard.register(target_key):
                if not was_given_up:
                    self._notifier.notify(f"device_manager_conflict_{target_key}",
                                          "Device Manager: Gerät wird ständig zurückgesetzt",
                                          f"Gerät „{device.display_name}“ wird ständig von außen zurückgesetzt – "
                                          "steuert noch ein anderes Werkzeug diese Werte? Der Device Manager "
                                          "überschreibt es bis zum nächsten Neustart nicht mehr.")
                return False
            for key, value in external.items():
                device.accept_external_info(key,
                                            value)
            self._save_load_adapter_device.save(device)
            self._save_load_adapter_device.apply_overridden(device)
            return True
        await self._run_if_changed(work)

    async def apply_all_overridden(self) -> None:
        """Nach dem Start einmal Soll gegen Ist für alle Geräte (3.14.3).

        Integrationen setzen ihre Werte, bevor unsere Listener laufen.
        """
        async def work() -> None:
            for device in self._save_load_adapter_device.load_all():
                self._save_load_adapter_device.apply_overridden(device)
        await self._run(work)

    async def handle_area_changed(self, device_id: str) -> None:
        """Bereich in HA geändert: ``SUB_AREA_ID`` an den neuen HA-Bereich anpassen.

        HA-Bereich eines Unterbereichs → dieser; Hauptbereich des bisherigen
        Unterbereichs → bleibt; sonst kein Unterbereich mehr. Ohne Änderung
        (z. B. Echo von ``SyncArea``) keine Syncs.
        """
        async def work() -> bool:
            device = self._save_load_adapter_device.load(device_id)
            area_id = device.get(_KEY.AREA_ID)
            current_id = device.get(_KEY.SUB_AREA_ID)
            sub_areas = {sub_area.id: sub_area for sub_area in self._save_load_adapter_sub_area.load_all()}
            match = next((sub_area.id for sub_area in sub_areas.values()
                          if area_id is not None and sub_area.get(SubAreaMemberKey.HA_AREA_ID) == area_id), None)
            current = sub_areas.get(current_id) if current_id is not None else None
            if match is None and current is not None and current.get(SubAreaMemberKey.PARENT_ID) == area_id:
                match = current.id
            if match == current_id:
                return False
            device.set(_KEY.SUB_AREA_ID,
                       match)
            self._save_load_adapter_device.save(device)
            return True
        await self._run_if_changed(work)

    async def discard_expired(self) -> None:
        """Daten aller in HA gelöschten Geräte mit abgelaufener Frist endgültig entfernen."""
        async def work() -> None:
            now = self._now()
            for device in self._save_load_adapter_device.load_all():
                if not device.exists and device.is_expired(now):
                    self._save_load_adapter_device.discard(device)
        await self._run(work)

    def _existing(self, device_ids: list[str]) -> list[ItemDevice]:
        devices = self._save_load_adapter_device.load_many(device_ids)
        for device in devices:
            if not device.exists:
                raise ErrorNotFound(code="not_found",
                                    message=f"Gerät {device.id} gibt es in HA nicht")
        return devices

    def _has_other_home(self,
                        entity: ItemEntity,
                        device_id: str) -> bool:
        """Hat die Entität ein anderes Original-Gerät, das es in HA gibt?"""
        home_id = entity.home_device_id
        return (home_id is not None
                and home_id != device_id
                and self._save_load_adapter_device.exists(home_id)
                and self._save_load_adapter_device.load(home_id).exists)

    def _check_category(self, category_id: str | None) -> None:
        if category_id is not None and not self._save_load_adapter_category.exists(category_id):
            raise ErrorNotFound(code="not_found",
                                message=f"Kategorie {category_id} gibt es nicht")

    def _check_person(self, person_id: str | None) -> None:
        if person_id is not None and not self._save_load_adapter_person.exists(person_id):
            raise ErrorNotFound(code="not_found",
                                message=f"Person {person_id} gibt es nicht")

    def _check_labels(self, label_ids: frozenset[str]) -> None:
        """Nur normale Labels, die es gibt; gepflegte gelten als nicht vorhanden (wie heute)."""
        for label_id in label_ids:
            if (not self._save_load_adapter_label.exists(label_id)
                    or self._save_load_adapter_label.load(label_id).is_managed):
                raise ErrorNotFound(code="not_found",
                                    message=f"Label {label_id} gibt es nicht")

    def _set_labels(self,
                    devices: list[ItemDevice],
                    add: frozenset[str],
                    remove: frozenset[str]) -> None:
        self._check_labels(add)
        managed = frozenset(label.id for label in self._save_load_adapter_label.load_managed())
        for device in devices:
            device.add_labels(add)
            device.remove_labels(remove - managed)
            self._save_load_adapter_device.save(device)

    def _area_target(self, target: str | None) -> tuple[str | None, str | None]:
        """``(AREA_ID, SUB_AREA_ID)`` für Hauptbereich, Unterbereich (auch über seinen HA-Bereich) oder ``None``."""
        if target is None:
            return None, None
        sub_area = self._sub_area_of(target)
        if sub_area is not None:
            return sub_area.get(SubAreaMemberKey.PARENT_ID), sub_area.id
        if not self._save_load_adapter_area.exists(target):
            raise ErrorNotFound(code="not_found",
                                message=f"Bereich {target} gibt es nicht")
        return target, None

    def _sub_area_of(self, target: str) -> ItemSubArea | None:
        if self._save_load_adapter_sub_area.exists(target):
            return self._save_load_adapter_sub_area.load(target)
        return next((sub_area for sub_area in self._save_load_adapter_sub_area.load_all()
                     if sub_area.get(SubAreaMemberKey.HA_AREA_ID) == target), None)


def _update_name(device: ItemDevice,
                 value: str | None,
                 reset: bool) -> None:
    if device.is_own:
        if value and not reset:
            device.rename(value)
            device.reset_name()
        return
    if reset or not value or value == device.get(_KEY.NAME):
        device.reset_name()
    else:
        device.rename(value)
