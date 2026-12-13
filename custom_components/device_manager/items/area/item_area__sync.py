"""Gleicht die Unterbereiche in HA an Modus und unsere Daten an (Class Scheme.md, 2.5.2, 3.8)."""

from typing import Final, override

from ...framework.naming import unique_name
from ...framework.sync import Sync
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from ..settings.item_settings__enum_subarea_mode import EnumSubareaMode
from ..settings.item_settings__member_key import SettingsMemberKey
from ..settings.item_settings__save_load_adapter import SaveLoadAdapterSettings
from .item_area import ItemArea
from .item_area__member_key import AreaMemberKey
from .item_area__save_load_adapter import SaveLoadAdapterArea
from .item_area__service import release_sub_area
from .item_sub_area import ItemSubArea
from .item_sub_area__member_key import SubAreaMemberKey
from .item_sub_area__save_load_adapter import SaveLoadAdapterSubArea

_A: Final = AreaMemberKey
_S: Final = SubAreaMemberKey
_TEMP_NAME: Final = "~"


class SyncArea(Sync):
    """Reihenfolge: aufräumen, HA-Bereich da oder nicht, Name/Icon/Etage, Geräte.

    Aufräumen: Fehlt der Hauptbereich oder der eigene HA-Bereich (in HA
    gelöscht, während der Device Manager nicht lief), verschwindet der
    Unterbereich wie bei ``ServiceArea.handle_removed``.
    """

    def __init__(self, *,
                 save_load_adapter_area: SaveLoadAdapterArea,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_settings: SaveLoadAdapterSettings) -> None:
        self._save_load_adapter_area: Final[SaveLoadAdapterArea] = save_load_adapter_area
        self._save_load_adapter_sub_area: Final[SaveLoadAdapterSubArea] = save_load_adapter_sub_area
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_settings: Final[SaveLoadAdapterSettings] = save_load_adapter_settings

    @override
    async def run(self) -> None:
        settings = self._save_load_adapter_settings.load_main()
        mode = settings.get(SettingsMemberKey.SUBAREA_MODE)
        areas = {area.id: area for area in self._save_load_adapter_area.load_all()}
        sub_areas = self._clean_up(areas)
        for sub_area in sub_areas:
            if settings.subareas_are_areas and not sub_area.is_area:
                self._create_ha_area(sub_area,
                                     areas,
                                     mode)
            elif not settings.subareas_are_areas and sub_area.is_area:
                self._remove_ha_area(sub_area,
                                     areas)
        if settings.subareas_are_areas:
            self._update_ha_areas(sub_areas,
                                  areas,
                                  mode)
        self._place_devices(sub_areas)

    def _clean_up(self, areas: dict[str, ItemArea]) -> list[ItemSubArea]:
        kept: list[ItemSubArea] = []
        for sub_area in self._save_load_adapter_sub_area.load_all():
            ha_area_id = sub_area.get(_S.HA_AREA_ID)
            if sub_area.get(_S.PARENT_ID) not in areas or (ha_area_id is not None and ha_area_id not in areas):
                release_sub_area(sub_area,
                                 self._save_load_adapter_sub_area,
                                 self._save_load_adapter_device)
            else:
                kept.append(sub_area)
        return kept

    def _create_ha_area(self,
                        sub_area: ItemSubArea,
                        areas: dict[str, ItemArea],
                        mode: EnumSubareaMode) -> None:
        parent = areas[sub_area.get(_S.PARENT_ID)]
        name = unique_name(sub_area.ha_base_name(parent_name=parent.get(_A.NAME),
                                                 mode=mode),
                           [area.get(_A.NAME) for area in areas.values()])
        area = self._save_load_adapter_area.create(name=name,
                                                   icon=sub_area.get(_S.ICON),
                                                   floor_id=parent.get(_A.FLOOR_ID))
        areas[area.id] = area
        sub_area.set(_S.HA_AREA_ID,
                     area.id)
        sub_area.set(_S.HA_NAME,
                     area.get(_A.NAME))
        self._save_load_adapter_sub_area.save(sub_area)

    def _remove_ha_area(self,
                        sub_area: ItemSubArea,
                        areas: dict[str, ItemArea]) -> None:
        ha_area_id = sub_area.get(_S.HA_AREA_ID)
        if ha_area_id is not None:
            self._save_load_adapter_area.remove(areas.pop(ha_area_id))
        sub_area.set(_S.HA_AREA_ID,
                     None)
        sub_area.set(_S.HA_NAME,
                     None)
        self._save_load_adapter_sub_area.save(sub_area)

    def _update_ha_areas(self,
                         sub_areas: list[ItemSubArea],
                         areas: dict[str, ItemArea],
                         mode: EnumSubareaMode) -> None:
        """Name mit Zähler, Icon, Etage des Hauptbereichs; Tauschen von Namen in zwei Schritten."""
        own = {sub_area.get(_S.HA_AREA_ID): sub_area for sub_area in sub_areas if sub_area.is_area}
        taken = [area.get(_A.NAME) for area in areas.values() if area.id not in own]
        targets: dict[str, str] = {}
        for ha_area_id, sub_area in sorted(own.items(),
                                           key=lambda pair: _order(pair[1], areas)):
            parent = areas[sub_area.get(_S.PARENT_ID)]
            name = unique_name(sub_area.ha_base_name(parent_name=parent.get(_A.NAME),
                                                     mode=mode),
                               taken)
            taken.append(name)
            if ha_area_id is not None:
                targets[ha_area_id] = name
        for ha_area_id, name in targets.items():
            holder = next((areas[other] for other, other_name in targets.items()
                           if other != ha_area_id and areas[other].get(_A.NAME).casefold() == name.casefold()), None)
            if holder is not None:
                holder.rename(unique_name(_TEMP_NAME,
                                          [area.get(_A.NAME) for area in areas.values()]))
                self._save_load_adapter_area.save(holder)
        for ha_area_id, name in targets.items():
            sub_area = own[ha_area_id]
            area = areas[ha_area_id]
            if area.get(_A.NAME) != name:
                area.rename(name)
            area.set(_A.ICON,
                     sub_area.get(_S.ICON))
            area.set(_A.FLOOR_ID,
                     areas[sub_area.get(_S.PARENT_ID)].get(_A.FLOOR_ID))
            self._save_load_adapter_area.save(area)
            if sub_area.get(_S.HA_NAME) != name:
                sub_area.set(_S.HA_NAME,
                             name)
                self._save_load_adapter_sub_area.save(sub_area)

    def _place_devices(self, sub_areas: list[ItemSubArea]) -> None:
        """Gerät mit ``SUB_AREA_ID`` in den HA-Bereich des Unterbereichs, sonst in den Hauptbereich."""
        by_id = {sub_area.id: sub_area for sub_area in sub_areas}
        for device in self._save_load_adapter_device.load_all():
            sub_area_id = device.get(DeviceMemberKey.SUB_AREA_ID)
            if sub_area_id is None:
                continue
            sub_area = by_id.get(sub_area_id)
            if sub_area is None:
                device.set(DeviceMemberKey.SUB_AREA_ID,
                           None)
                self._save_load_adapter_device.save(device)
                continue
            target = sub_area.get(_S.HA_AREA_ID) or sub_area.get(_S.PARENT_ID)
            if device.exists and device.get(DeviceMemberKey.AREA_ID) != target:
                device.set(DeviceMemberKey.AREA_ID,
                           target)
                self._save_load_adapter_device.save(device)


def _order(sub_area: ItemSubArea,
           areas: dict[str, ItemArea]) -> tuple[str, str, str]:
    """Feste Reihenfolge für die Zähler: Hauptbereich, Kurzname, ID."""
    return (areas[sub_area.get(_S.PARENT_ID)].get(_A.NAME).casefold(),
            sub_area.get(_S.NAME).casefold(),
            sub_area.id)
