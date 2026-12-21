"""Ändert unsere Daten zu Personen, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.7, 3.3).
Farbe und eigenes Icon; Anlegen, Umbenennen und Löschen bleiben HA vorbehalten (2.7.3).
"""

import asyncio
from collections.abc import Callable
from typing import Final

from ...framework.converter import CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorRule
from ...framework.service import Service
from ...framework.sync import Sync
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from .item_person__member_key import PersonMemberKey
from .item_person__save_load_adapter import SaveLoadAdapterPerson


class ServicePerson(Service):
    """Ändert unsere Daten zu Personen, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.7, 3.3)."""

    # member
    # region
    _SETTABLE: Final = {key.name: key for key in (PersonMemberKey.COLOR, PersonMemberKey.OWN_ICON)}
    # endregion

    # new
    # region
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_person: SaveLoadAdapterPerson,
                 save_load_adapter_device: SaveLoadAdapterDevice) -> None:
        """``save_load_adapter_device`` lädt und speichert die Geräte einer gelöschten Person.
        ``lock``, ``syncs`` und ``notify_updated`` gehören zum Rahmen von ``Service``.
        """
        super().__init__(lock=lock, syncs=syncs, notify_updated=notify_updated)
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
    # endregion

    # methods
    # region
    async def update(self, person_id: str, values: dict[str, JsonValueType]) -> None:
        """``color``, ``own_icon`` (``""``/``None`` = keins); sonst ``ErrorRule``.
        Prüft nicht, ob HA die Person schon zeigt: direkt nach dem Anlegen fehlt sie dort eventuell noch.
        """
        async def work() -> None:
            for key in values:
                if key not in self._SETTABLE:
                    raise ErrorRule(code="key_invalid", message=f"{key} lässt sich an einer Person nicht ändern")
            person = self._save_load_adapter_person.load_or_new(person_id)
            for key, value in values.items():
                person.set(self._SETTABLE[key], CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
            self._save_load_adapter_person.save(person)
        await self._run(work)

    async def handle_changed(self, person_id: str) -> None:
        """Person in HA angelegt oder geändert: leere Work, der Rahmen lässt die Syncs laufen."""
        async def work() -> None:
            pass
        await self._run(work)

    async def handle_removed(self, person_id: str) -> None:
        """Person in HA gelöscht: Zuordnung an ihren Geräten leeren, unseren Eintrag entfernen (2.7.2)."""
        async def work() -> None:
            for device in self._save_load_adapter_device.load_by_person(person_id):
                device.set(DeviceMemberKey.PERSON_ID, None)
                self._save_load_adapter_device.save(device)
            self._save_load_adapter_person.discard(person_id)
        await self._run(work)
    # endregion
