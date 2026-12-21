"""Ändert die Einstellungen und beschreibt vorab die Folgen (Class Scheme.md, 2.2, 3.3).
``update`` setzt nur die Werte; Unterbereiche und Labels gleichen ``SyncArea`` und ``SyncLabel`` im Rahmen an.
``preview`` ist ein Getter ohne Rahmen: Es setzt die Werte an einem
geladenen Item, speichert es aber nicht.
"""

import asyncio
from collections.abc import Callable
from typing import Final

from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorRule
from ...framework.item import MemberKeySettable
from ...framework.service import Service
from ...framework.sync import Sync
from ..area.item_area__member_key import AreaMemberKey
from ..area.item_area__save_load_adapter import SaveLoadAdapterArea
from ..area.item_sub_area import ItemSubArea
from ..area.item_sub_area__member_key import SubAreaMemberKey
from ..area.item_sub_area__save_load_adapter import SaveLoadAdapterSubArea
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from ..label.item_label__enum_managed_label_kind import EnumManagedLabelKind
from ..label.item_label__member_key import LabelMemberKey
from ..label.item_label__save_load_adapter import SaveLoadAdapterLabel
from .item_settings import ItemSettings
from .item_settings__enum_subarea_mode import CONVERTER_JSON_ENUM_SUBAREA_MODE, EnumSubareaMode
from .item_settings__member_key import SettingsMemberKey
from .item_settings__save_load_adapter import SaveLoadAdapterSettings


class ServiceSettings(Service):
    """Ändert die Einstellungen und beschreibt vorab die Folgen (Class Scheme.md, 2.2, 3.3)."""

    # member
    # region
    _LABEL_FLAGS: Final[tuple[tuple[MemberKeySettable[bool], EnumManagedLabelKind, str], ...]] = (
        (SettingsMemberKey.PERSON_LABELS, EnumManagedLabelKind.PERSON, "Personen"),
        (SettingsMemberKey.CATEGORY_LABELS, EnumManagedLabelKind.CATEGORY, "Kategorien"))
    # endregion

    # new
    # region
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_settings: SaveLoadAdapterSettings,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 save_load_adapter_label: SaveLoadAdapterLabel,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_area: SaveLoadAdapterArea) -> None:
        """Die SaveLoadAdapter neben ``save_load_adapter_settings`` liefern nur Zahlen und Namen für ``preview``.
        ``lock``, ``syncs`` und ``notify_updated`` gehören zum Rahmen von ``Service``.
        """
        super().__init__(lock=lock, syncs=syncs, notify_updated=notify_updated)
        self._save_load_adapter_settings: Final[SaveLoadAdapterSettings] = save_load_adapter_settings
        self._save_load_adapter_sub_area: Final[SaveLoadAdapterSubArea] = save_load_adapter_sub_area
        self._save_load_adapter_label: Final[SaveLoadAdapterLabel] = save_load_adapter_label
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_area: Final[SaveLoadAdapterArea] = save_load_adapter_area
    # endregion

    # methods
    # region
    async def update(self, values: dict[str, JsonValueType]) -> ItemSettings:
        """Schlüssel wie in der Datei; ein unbekannter → ``ErrorRule("key_invalid")``."""
        async def work() -> ItemSettings:
            settings = self._save_load_adapter_settings.load_main()
            _apply(settings, values)
            self._save_load_adapter_settings.save(settings)
            return settings
        return await self._run(work)

    def preview(self, values: dict[str, JsonValueType]) -> list[str]:
        """Hinweistexte für den Dialog, was sich in HA ändern würde; ändert nichts."""
        old = self._save_load_adapter_settings.load_main()
        new = self._save_load_adapter_settings.load_main()
        _apply(new, values)
        lines = self._sub_area_lines(old, new)
        for key, kind, title in self._LABEL_FLAGS:
            if new.get(key) == old.get(key):
                continue
            if new.get(key):
                lines.append(f"{title}-Labels werden in HA angelegt und an die Geräte gehängt.")
            else:
                count = sum(1 for label in self._save_load_adapter_label.load_managed()
                            if label.get(LabelMemberKey.MANAGED_KIND) is kind)
                lines.append(f"{_count(count, f'{title}-Label wird', f'{title}-Labels werden')} aus HA entfernt.")
        return lines

    def _sub_area_lines(self, old: ItemSettings, new: ItemSettings) -> list[str]:
        """Hinweistexte zum Moduswechsel; ohne Wechsel oder ohne Unterbereiche keine."""
        old_mode, new_mode = old.get(SettingsMemberKey.SUBAREA_MODE), new.get(SettingsMemberKey.SUBAREA_MODE)
        sub_areas = self._save_load_adapter_sub_area.load_all()
        if new_mode == old_mode or not sub_areas: return []
        n = len(sub_areas)
        old_area, new_area = old.subareas_are_areas, new.subareas_are_areas
        if old_area and not new_area:
            devices = self._device_count([sub_area for sub_area in sub_areas if sub_area.is_area])
            how = "als Label abgebildet" if new_mode is EnumSubareaMode.LABEL else "nur noch im Device Manager geführt"
            return [f"{_count(n, 'Unterbereich wird', 'Unterbereiche werden')} in HA als Bereich gelöscht und "
                    f"{how}; {_count(devices, 'Gerät kommt in seinen', 'Geräte kommen in ihren')} Hauptbereich."]
        if new_area and not old_area:
            devices = self._device_count(sub_areas)
            extra = ", die Unterbereichs-Labels entfallen" if old_mode is EnumSubareaMode.LABEL else ""
            what = _count(n,
                          "Unterbereich wird in HA als eigener Bereich",
                          "Unterbereiche werden in HA als eigene Bereiche")
            return [f"{what} angelegt; {_count(devices, 'Gerät zieht', 'Geräte ziehen')} dorthin um{extra}."]
        if not new_area:
            if new_mode is EnumSubareaMode.LABEL:
                return ["Unterbereichs-Labels werden in HA angelegt und an die Geräte gehängt."]
            return [f"{'Das Label' if n == 1 else 'Die Labels'} von {_count(n, 'Unterbereich', 'Unterbereichen')} "
                    f"{'wird' if n == 1 else 'werden'} aus HA entfernt; "
                    f"{'den Unterbereich' if n == 1 else 'die Unterbereiche'} gibt es dann nur noch im Device Manager."]
        example = sub_areas[0]
        parent_id = example.get(SubAreaMemberKey.PARENT_ID)
        parent_name = ""
        if self._save_load_adapter_area.exists(parent_id):
            parent_name = self._save_load_adapter_area.load(parent_id).get(AreaMemberKey.NAME)
        old_name = example.ha_base_name(parent_name=parent_name, mode=old_mode)
        new_name = example.ha_base_name(parent_name=parent_name, mode=new_mode)
        return [f"{_count(n, 'Bereich', 'Bereiche')} in HA {'wird' if n == 1 else 'werden'} umbenannt, "
                f"z. B. „{old_name}“ → „{new_name}“ (bei gleichen Namen mit Zähler)."]

    def _device_count(self, sub_areas: list[ItemSubArea]) -> int:
        """Vorhandene Geräte, die einem dieser Unterbereiche zugeordnet sind."""
        return sum(1 for sub_area in sub_areas
                   for device in self._save_load_adapter_device.load_by_sub_area(sub_area.id)
                   if device.exists)
    # endregion


def _apply(settings: ItemSettings, values: dict[str, JsonValueType]) -> None:
    """Nur die Schlüssel in ``values`` setzen; bei Farben gilt ``""`` als keine Farbe."""
    for key, value in values.items():
        match key:
            case SettingsMemberKey.SUBAREA_MODE.name:
                settings.set(SettingsMemberKey.SUBAREA_MODE, CONVERTER_JSON_ENUM_SUBAREA_MODE.from_json(value))
            case SettingsMemberKey.SUBAREA_COLOR.name:
                settings.set(SettingsMemberKey.SUBAREA_COLOR, CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
            case SettingsMemberKey.CATEGORY_COLOR.name:
                settings.set(SettingsMemberKey.CATEGORY_COLOR, CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
            case SettingsMemberKey.PERSON_LABELS.name:
                settings.set(SettingsMemberKey.PERSON_LABELS, CONVERTER_JSON_BOOL.from_json(value))
            case SettingsMemberKey.CATEGORY_LABELS.name:
                settings.set(SettingsMemberKey.CATEGORY_LABELS, CONVERTER_JSON_BOOL.from_json(value))
            case SettingsMemberKey.SHOW_COUNTS.name:
                settings.set(SettingsMemberKey.SHOW_COUNTS, CONVERTER_JSON_BOOL.from_json(value))
            case _:
                raise ErrorRule(code="key_invalid", message=f"{key} ist keine Einstellung")


def _count(n: int, one: str, many: str) -> str:
    """Anzahl mit passender Ein- oder Mehrzahl, z. B. „1 Gerät kommt“ / „3 Geräte kommen“."""
    return f"{n} {one if n == 1 else many}"
