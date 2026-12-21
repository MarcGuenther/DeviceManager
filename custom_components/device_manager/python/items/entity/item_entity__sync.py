"""Hängt Entitäten an das Gerät, an das sie nach der Regel gehören (Class Scheme.md, 2.3.5, 3.8).
Soll gegen Ist in jedem Durchlauf, auch für später angelegte Entitäten.
Jede nicht festgehaltene Entität in HA: Ist ihr Original-Gerät
zusammengefasst → an das Ziel, sonst zurück ans Original. Aufgegebene
Entitäten (3.14.2) bleiben, wie sie sind.
"""

from typing import Final, override

from ...framework.conflict_guard import ConflictGuard
from ...framework.sync import Sync
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from .item_entity__member_key import EntityMemberKey
from .item_entity__save_load_adapter import SaveLoadAdapterEntity, conflict_key


class SyncEntity(Sync):
    """Hängt Entitäten an das Gerät, an das sie nach der Regel gehören (Class Scheme.md, 2.3.5, 3.8)."""

    # new
    # region
    def __init__(self, *,
                 save_load_adapter_entity: SaveLoadAdapterEntity,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 conflict_guard: ConflictGuard) -> None:
        """``save_load_adapter_device`` liefert die Zusammenfassungen; was ``conflict_guard`` aufgegeben hat, bleibt."""
        self._save_load_adapter_entity: Final[SaveLoadAdapterEntity] = save_load_adapter_entity
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._conflict_guard: Final[ConflictGuard] = conflict_guard
    # endregion

    # methods
    # region
    @override
    async def run(self) -> None:
        merged_into = {device.id: device.get(DeviceMemberKey.MERGED_INTO_ID)
                       for device in self._save_load_adapter_device.load_all()}
        for entity in self._save_load_adapter_entity.load_all():
            if not entity.exists or entity.get(EntityMemberKey.DEVICE_PINNED):
                continue
            if self._conflict_guard.is_given_up(conflict_key(entity.id)):
                continue
            home_id = entity.home_device_id
            target_id = None if home_id is None else merged_into.get(home_id)
            if target_id is None:
                entity.reset_info(EntityMemberKey.DEVICE_ID)
            else:
                entity.set_info(EntityMemberKey.DEVICE_ID, target_id)
            self._save_load_adapter_entity.save(entity)
    # endregion
