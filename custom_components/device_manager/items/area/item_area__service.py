"""Ändert Bereiche und Unterbereiche, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.5, 3.3)."""

import asyncio
from collections.abc import Callable
from typing import Final

from ...framework.converter import CONVERTER_JSON_STR, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorNotFound, ErrorRule
from ...framework.naming import checked_name, unique_name
from ...framework.service import Service
from ...framework.sync import Sync
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from ..floor.item_floor__save_load_adapter import SaveLoadAdapterFloor
from ..settings.item_settings__enum_subarea_mode import EnumSubareaMode
from ..settings.item_settings__member_key import SettingsMemberKey
from ..settings.item_settings__save_load_adapter import SaveLoadAdapterSettings
from .item_area import ItemArea
from .item_area__member_key import AreaMemberKey
from .item_area__save_load_adapter import SaveLoadAdapterArea
from .item_sub_area import PREFIX_SEPARATOR, ItemSubArea
from .item_sub_area__member_key import SubAreaMemberKey
from .item_sub_area__save_load_adapter import SaveLoadAdapterSubArea

_A: Final = AreaMemberKey
_S: Final = SubAreaMemberKey
_AREA_KEYS: Final = frozenset({_A.NAME.name, _A.ICON.name, _A.FLOOR_ID.name})
_SUB_KEYS: Final = frozenset({_S.NAME.name, _S.ICON.name, _S.COLOR.name})
_MOVE_KEYS: Final = frozenset({_A.FLOOR_ID.name})


class ServiceArea(Service):
    """Haupt- und Unterbereiche; die Folgen in HA (Namen, Etage, Geräte) zieht ``SyncArea`` nach (2.5.4)."""

    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_area: SaveLoadAdapterArea,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 save_load_adapter_floor: SaveLoadAdapterFloor,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_settings: SaveLoadAdapterSettings) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         notify_updated=notify_updated)
        self._save_load_adapter_area: Final[SaveLoadAdapterArea] = save_load_adapter_area
        self._save_load_adapter_sub_area: Final[SaveLoadAdapterSubArea] = save_load_adapter_sub_area
        self._save_load_adapter_floor: Final[SaveLoadAdapterFloor] = save_load_adapter_floor
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_settings: Final[SaveLoadAdapterSettings] = save_load_adapter_settings

    async def create(self, *,
                     name: str,
                     icon: str | None,
                     floor_id: str | None) -> ItemArea:
        """Hauptbereich in HA; bei gleichem Namen mit Zähler."""
        async def work() -> ItemArea:
            floor = self._checked_floor(floor_id)
            return self._save_load_adapter_area.create(name=self._free_name(checked_name(name),
                                                                            own_id=None),
                                                       icon=icon or None,
                                                       floor_id=floor)
        return await self._run(work)

    async def update(self,
                     area_id: str,
                     values: dict[str, JsonValueType]) -> None:
        """``name`` (mit Zähler), ``icon``, ``floor_id`` eines Hauptbereichs; sonst ``ErrorRule``."""
        async def work() -> None:
            _check_keys(values,
                        _AREA_KEYS,
                        "einem Bereich")
            area = self._load_main(area_id)
            for key, value in values.items():
                if key == _A.NAME.name:
                    area.rename(self._free_name(checked_name(CONVERTER_JSON_STR.from_json(value)),
                                                own_id=area_id))
                elif key == _A.ICON.name:
                    area.set(_A.ICON,
                             CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
                else:
                    area.set(_A.FLOOR_ID,
                             self._checked_floor(CONVERTER_JSON_STR_NULLABLE.from_json(value)))
            self._save_load_adapter_area.save(area)
        await self._run(work)

    async def delete(self,
                     area_id: str,
                     delete_subs: bool) -> None:
        """Hauptbereich löschen; seine Unterbereiche werden gelöscht oder zu Hauptbereichen."""
        async def work() -> None:
            area = self._load_main(area_id)
            for sub_area in self._save_load_adapter_sub_area.load_children(area_id):
                if delete_subs:
                    self._delete_sub(sub_area,
                                     move_devices_to=None)
                else:
                    self._sub_to_main(sub_area,
                                      floor_id=area.get(_A.FLOOR_ID))
            self._save_load_adapter_area.remove(area)
        await self._run(work)

    async def move(self,
                   id: str,
                   parent_id: str | None,
                   values: dict[str, JsonValueType]) -> None:
        """Vier Fälle: Hauptbereich → Unterbereich, Unterbereich → anderer Hauptbereich,
        Unterbereich → Hauptbereich, Hauptbereich → andere Etage.

        ``values`` kennt nur ``floor_id``; fehlt es, bleibt die Etage (ein
        Unterbereich behält die seines bisherigen Hauptbereichs).
        """
        async def work() -> None:
            _check_keys(values,
                        _MOVE_KEYS,
                        "beim Verschieben")
            if self._save_load_adapter_sub_area.exists(id):
                self._move_sub(self._save_load_adapter_sub_area.load(id),
                               parent_id,
                               values)
            else:
                self._move_main(self._load_main(id),
                                parent_id,
                                values)
        await self._run(work)

    async def create_sub(self, *,
                         parent_id: str,
                         name: str,
                         icon: str | None,
                         color: str | None) -> ItemSubArea:
        """Unterbereich anlegen; den HA-Bereich dazu legt ``SyncArea`` an."""
        async def work() -> ItemSubArea:
            self._load_main(parent_id)
            return self._save_load_adapter_sub_area.create(parent_id=parent_id,
                                                           name=name,
                                                           icon=icon or None,
                                                           color=color or None)
        return await self._run(work)

    async def update_sub(self,
                         sub_area_id: str,
                         values: dict[str, JsonValueType]) -> None:
        """``name`` (Kurzname), ``icon``, ``color``; sonst ``ErrorRule``."""
        async def work() -> None:
            _check_keys(values,
                        _SUB_KEYS,
                        "einem Unterbereich")
            sub_area = self._save_load_adapter_sub_area.load(sub_area_id)
            for key, value in values.items():
                if key == _S.NAME.name:
                    sub_area.rename(CONVERTER_JSON_STR.from_json(value))
                elif key == _S.ICON.name:
                    sub_area.set(_S.ICON,
                                 CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
                else:
                    sub_area.set(_S.COLOR,
                                 CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
            self._save_load_adapter_sub_area.save(sub_area)
        await self._run(work)

    async def delete_sub(self, sub_area_id: str) -> None:
        """Geräte kommen in den Hauptbereich, ein vorhandener HA-Bereich wird gelöscht."""
        async def work() -> None:
            sub_area = self._save_load_adapter_sub_area.load(sub_area_id)
            self._delete_sub(sub_area,
                             move_devices_to=sub_area.get(_S.PARENT_ID))
        await self._run(work)

    async def handle_changed(self, ha_area_id: str) -> None:
        """Bereich in HA angelegt oder geändert; ein Umbenennen in HA übernehmen (2.5.3)."""
        async def work() -> None:
            sub_area = self._save_load_adapter_sub_area.find_by_ha_area(ha_area_id)
            if sub_area is None or not self._save_load_adapter_area.exists(ha_area_id):
                return
            ha_name = self._save_load_adapter_area.load(ha_area_id).get(_A.NAME)
            if not sub_area.is_renamed_in_ha(ha_name):
                return
            short: str | None = ha_name
            mode = self._save_load_adapter_settings.load_main().get(SettingsMemberKey.SUBAREA_MODE)
            if mode == EnumSubareaMode.PREFIXED:
                short = self._short_name(sub_area,
                                         ha_name)
            if short is None:
                release_sub_area(sub_area,
                                 self._save_load_adapter_sub_area,
                                 self._save_load_adapter_device)
                return
            sub_area.rename(short)
            sub_area.set(_S.HA_NAME,
                         ha_name)
            self._save_load_adapter_sub_area.save(sub_area)
        await self._run(work)

    async def handle_removed(self, ha_area_id: str) -> None:
        """Bereich in HA gelöscht: sein Unterbereich verschwindet; Unterbereiche eines Hauptbereichs
        werden zu normalen Bereichen (mit HA-Bereich) oder verschwinden. Geräte verlieren ``SUB_AREA_ID``."""
        async def work() -> bool:
            own = self._save_load_adapter_sub_area.find_by_ha_area(ha_area_id)
            affected = ([own] if own is not None else []) + self._save_load_adapter_sub_area.load_children(ha_area_id)
            for sub_area in affected:
                release_sub_area(sub_area,
                                 self._save_load_adapter_sub_area,
                                 self._save_load_adapter_device)
            return bool(affected)
        await self._run_if_changed(work)

    def _move_sub(self,
                  sub_area: ItemSubArea,
                  parent_id: str | None,
                  values: dict[str, JsonValueType]) -> None:
        if parent_id is None:
            if _A.FLOOR_ID.name in values:
                floor_id = self._checked_floor(CONVERTER_JSON_STR_NULLABLE.from_json(values[_A.FLOOR_ID.name]))
            else:
                floor_id = self._parent_floor(sub_area)
            self._sub_to_main(sub_area,
                              floor_id=floor_id)
            return
        self._load_main(parent_id)
        if parent_id == sub_area.get(_S.PARENT_ID):
            return
        sub_area.set(_S.PARENT_ID,
                     parent_id)
        self._save_load_adapter_sub_area.save(sub_area)

    def _move_main(self,
                   area: ItemArea,
                   parent_id: str | None,
                   values: dict[str, JsonValueType]) -> None:
        if parent_id is None:
            if _A.FLOOR_ID.name in values:
                area.set(_A.FLOOR_ID,
                         self._checked_floor(CONVERTER_JSON_STR_NULLABLE.from_json(values[_A.FLOOR_ID.name])))
                self._save_load_adapter_area.save(area)
            return
        if parent_id == area.id:
            raise ErrorRule(code="invalid_parent",
                            message="Ein Bereich kann nicht in sich selbst liegen")
        self._load_main(parent_id)
        if self._save_load_adapter_sub_area.load_children(area.id):
            raise ErrorRule(code="invalid_parent",
                            message="Ein Bereich mit Unterbereichen kann selbst kein Unterbereich werden")
        sub_area = self._save_load_adapter_sub_area.create(parent_id=parent_id,
                                                           name=area.get(_A.NAME),
                                                           icon=area.get(_A.ICON),
                                                           color=None)
        sub_area.set(_S.HA_AREA_ID,
                     area.id)
        sub_area.set(_S.HA_NAME,
                     area.get(_A.NAME))
        self._save_load_adapter_sub_area.save(sub_area)
        for device in self._save_load_adapter_device.load_all():
            if device.get(DeviceMemberKey.AREA_ID) == area.id:
                device.set(DeviceMemberKey.SUB_AREA_ID,
                           sub_area.id)
                self._save_load_adapter_device.save(device)

    def _sub_to_main(self,
                     sub_area: ItemSubArea,
                     *,
                     floor_id: str | None) -> None:
        """Unterbereich wird eigenständiger Hauptbereich; Name = Kurzname mit Zähler."""
        ha_area_id = sub_area.get(_S.HA_AREA_ID)
        if ha_area_id is not None and self._save_load_adapter_area.exists(ha_area_id):
            area = self._save_load_adapter_area.load(ha_area_id)
            area.rename(self._free_name(sub_area.get(_S.NAME),
                                        own_id=ha_area_id))
            area.set(_A.FLOOR_ID,
                     floor_id)
            self._save_load_adapter_area.save(area)
        else:
            area = self._save_load_adapter_area.create(name=self._free_name(sub_area.get(_S.NAME),
                                                                            own_id=None),
                                                       icon=sub_area.get(_S.ICON),
                                                       floor_id=floor_id)
        for device in self._save_load_adapter_device.load_by_sub_area(sub_area.id):
            device.set(DeviceMemberKey.AREA_ID,
                       area.id)
            self._save_load_adapter_device.save(device)
        release_sub_area(sub_area,
                         self._save_load_adapter_sub_area,
                         self._save_load_adapter_device)

    def _delete_sub(self,
                    sub_area: ItemSubArea,
                    *,
                    move_devices_to: str | None) -> None:
        """Geräte lösen (wahlweise in ``move_devices_to``), HA-Bereich und Unterbereich löschen."""
        if move_devices_to is not None:
            for device in self._save_load_adapter_device.load_by_sub_area(sub_area.id):
                device.set(DeviceMemberKey.AREA_ID,
                           move_devices_to)
                self._save_load_adapter_device.save(device)
        release_sub_area(sub_area,
                         self._save_load_adapter_sub_area,
                         self._save_load_adapter_device)
        ha_area_id = sub_area.get(_S.HA_AREA_ID)
        if ha_area_id is not None and self._save_load_adapter_area.exists(ha_area_id):
            self._save_load_adapter_area.remove(self._save_load_adapter_area.load(ha_area_id))

    def _load_main(self, area_id: str) -> ItemArea:
        """Hauptbereich laden; der HA-Bereich eines Unterbereichs → ``ErrorRule("invalid_parent")``."""
        if (self._save_load_adapter_sub_area.find_by_ha_area(area_id) is not None
                or self._save_load_adapter_sub_area.exists(area_id)):
            raise ErrorRule(code="invalid_parent",
                            message="Ein Unterbereich ist hier nicht erlaubt")
        return self._save_load_adapter_area.load(area_id)

    def _parent_floor(self, sub_area: ItemSubArea) -> str | None:
        parent_id = sub_area.get(_S.PARENT_ID)
        if not self._save_load_adapter_area.exists(parent_id):
            return None
        return self._save_load_adapter_area.load(parent_id).get(_A.FLOOR_ID)

    def _short_name(self,
                    sub_area: ItemSubArea,
                    name: str) -> str | None:
        """Kurzname hinter „Hauptbereich · “; ``None``, wenn der Name nicht so beginnt."""
        parent_id = sub_area.get(_S.PARENT_ID)
        if not self._save_load_adapter_area.exists(parent_id):
            return None
        prefix = self._save_load_adapter_area.load(parent_id).get(_A.NAME) + PREFIX_SEPARATOR
        if not name.startswith(prefix) or len(name) == len(prefix):
            return None
        return name[len(prefix):]

    def _checked_floor(self, floor_id: str | None) -> str | None:
        """``""``/``None`` = keine Etage; eine unbekannte → ``ErrorNotFound``."""
        if not floor_id:
            return None
        if not self._save_load_adapter_floor.exists(floor_id):
            raise ErrorNotFound(code="not_found",
                                message=f"Etage {floor_id} gibt es nicht")
        return floor_id

    def _free_name(self,
                   name: str,
                   *,
                   own_id: str | None) -> str:
        """Name unter allen HA-Bereichen nur einmal, sonst Zähler."""
        return unique_name(name,
                           [area.get(_A.NAME)
                            for area in self._save_load_adapter_area.load_all()
                            if area.id != own_id])


def release_sub_area(sub_area: ItemSubArea,
                     save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                     save_load_adapter_device: SaveLoadAdapterDevice) -> None:
    """Unterbereich entfernen, seine Geräte verlieren ``SUB_AREA_ID``; ein HA-Bereich bleibt."""
    for device in save_load_adapter_device.load_by_sub_area(sub_area.id):
        device.set(DeviceMemberKey.SUB_AREA_ID,
                   None)
        save_load_adapter_device.save(device)
    save_load_adapter_sub_area.remove(sub_area)


def _check_keys(values: dict[str, JsonValueType],
                allowed: frozenset[str],
                where: str) -> None:
    """Vor jeder Änderung: ein unbekannter Schlüssel → ``ErrorRule("key_invalid")``, nichts geändert."""
    for key in values:
        if key not in allowed:
            raise ErrorRule(code="key_invalid",
                            message=f"{key} lässt sich {where} nicht ändern")
