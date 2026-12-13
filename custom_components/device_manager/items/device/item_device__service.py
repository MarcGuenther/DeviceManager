"""Bearbeitet Geräte, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.1.5, 3.3)."""

import asyncio
from collections.abc import Callable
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
from ..info.info import Info
from ..label.item_label__save_load_adapter import SaveLoadAdapterLabel
from ..person.item_person__save_load_adapter import SaveLoadAdapterPerson
from .item_device import ItemDevice
from .item_device__member_key import DeviceMemberKey
from .item_device__save_load_adapter import SaveLoadAdapterDevice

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
                 save_load_adapter_area: SaveLoadAdapterArea,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_person: SaveLoadAdapterPerson,
                 save_load_adapter_label: SaveLoadAdapterLabel,
                 conflict_guard: ConflictGuard,
                 notifier: Notifier) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         notify_updated=notify_updated)
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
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
        """Nur eigene Geräte; mit dem Gerät verschwinden auch unsere Daten dazu."""
        async def work() -> None:
            [device] = self._existing([device_id])
            if not device.can_delete:
                raise ErrorRule(code="not_own",
                                message="Nur eigene Geräte des Device Managers lassen sich löschen.")
            self._save_load_adapter_device.remove(device)
            self._save_load_adapter_device.purge(device)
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

    def _existing(self, device_ids: list[str]) -> list[ItemDevice]:
        devices = self._save_load_adapter_device.load_many(device_ids)
        for device in devices:
            if not device.exists:
                raise ErrorNotFound(code="not_found",
                                    message=f"Gerät {device.id} gibt es in HA nicht")
        return devices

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
