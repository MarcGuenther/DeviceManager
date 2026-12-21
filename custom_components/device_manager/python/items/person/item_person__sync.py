"""Räumt auf, was in HA gelöscht wurde, während der Device Manager nicht lief (Class Scheme.md, 2.7.2, 3.8).
Geräte mit unbekannter Person und Einträge ohne Person – einmal je Start.
Erst wenn HA fertig gestartet ist und mindestens eine Person zeigt, sonst
verschwänden beim Start alle Zuordnungen. Danach nicht mehr: Eine gerade
angelegte Person, die HA noch nicht zeigt, behält so ihre Farbe; spätere
Löschungen kommen als Event.
"""

from typing import Final, override

from ...framework.sync import Sync
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from .item_person__save_load_adapter import SaveLoadAdapterPerson


class SyncPerson(Sync):
    """Räumt auf, was in HA gelöscht wurde, während der Device Manager nicht lief (Class Scheme.md, 2.7.2, 3.8)."""

    # new
    # region
    def __init__(self, *,
                 save_load_adapter_person: SaveLoadAdapterPerson,
                 save_load_adapter_device: SaveLoadAdapterDevice) -> None:
        """``save_load_adapter_person`` nennt die Personen in HA,
        ``save_load_adapter_device`` die Geräte mit Besitzer.
        """
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._done = False
    # endregion

    # methods
    # region
    @override
    async def run(self) -> None:
        if self._done or not self._save_load_adapter_person.ready: return
        known = {person.id for person in self._save_load_adapter_person.load_all()}
        if not known: return
        self._done = True
        for device in self._save_load_adapter_device.load_all():
            person_id = device.get(DeviceMemberKey.PERSON_ID)
            if person_id is not None and person_id not in known:
                device.set(DeviceMemberKey.PERSON_ID, None)
                self._save_load_adapter_device.save(device)
        for person_id in self._save_load_adapter_person.stored_ids():
            if person_id not in known:
                self._save_load_adapter_person.discard(person_id)
    # endregion
