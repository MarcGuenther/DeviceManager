"""Tests für ServiceSettings und ApiSettings (Class Scheme.md, 2.2).

Test-Registries aus ``test_item_area``, ``test_item_label`` und
``test_item_device__save_load_adapter``, Test-Verbindung aus
``test_item_floor__service``.
"""

import asyncio

import pytest

from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import ErrorRule
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.area import SaveLoadAdapterArea, SaveLoadAdapterSubArea
from custom_components.device_manager.python.items.device import SaveLoadAdapterDevice
from custom_components.device_manager.python.items.label import SaveLoadAdapterLabel
from custom_components.device_manager.python.items.settings import (EnumSubareaMode,
                                                                    SaveLoadAdapterSettings,
                                                                    SettingsMemberKey)
from custom_components.device_manager.python.items.settings.item_settings__api import ApiSettings
from custom_components.device_manager.python.items.settings.item_settings__service import ServiceSettings
from tests.python.items.area.test_item_area import AreaEntryTest, AreaRegistryTest
from tests.python.items.device.test_item_device__save_load_adapter import HUE, ConfigEntriesTest, DeviceRegistryTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest
from tests.python.items.label.test_item_label import LabelEntryTest, LabelRegistryTest

SETTINGS = EnumSourceFileSection.SETTINGS


class Setup:
    """Unterbereich „Bett“ im Schlafzimmer mit eigenem HA-Bereich; Gerät ``hue1`` gehört dazu."""

    def __init__(self, source_file: SourceFile) -> None:
        self.source_file = source_file
        source_file.set_values(EnumSourceFileSection.SUB_AREAS, "s1",
                               {"parent_id": "schlaf", "name": "Bett", "ha_area_id": "bett"})
        source_file.set_values(EnumSourceFileSection.DEVICES, "hue1", {"sub_area_id": "s1"})
        source_file.set_values(EnumSourceFileSection.MANAGED_LABELS, "marc",
                               {"managed_kind": "person", "managed_target_id": "p_marc", "created": True})
        self.notified = 0
        areas = AreaRegistryTest([AreaEntryTest("schlaf", "Schlafzimmer", None, None),
                                  AreaEntryTest("bett", "Schlafzimmer · Bett", None, None)])
        self.service = ServiceSettings(lock=asyncio.Lock(),
                                       syncs=(),
                                       notify_updated=self._notify,
                                       save_load_adapter_settings=SaveLoadAdapterSettings(source_file=source_file),
                                       save_load_adapter_sub_area=SaveLoadAdapterSubArea(source_file=source_file),
                                       save_load_adapter_label=SaveLoadAdapterLabel(
                                           label_registry=LabelRegistryTest([LabelEntryTest("marc", "Marc")]),
                                           source_file=source_file),
                                       save_load_adapter_device=SaveLoadAdapterDevice(
                                           device_registry=DeviceRegistryTest([HUE]),
                                           config_entries=ConfigEntriesTest(),
                                           config_entry_id="dm_entry",
                                           source_file=source_file,
                                           conflict_guard=ConflictGuard(limit=5, window_seconds=30)),
                                       save_load_adapter_area=SaveLoadAdapterArea(area_registry=areas))

    def _notify(self) -> None:
        self.notified += 1


async def test_update_sets_values_and_empty_color_is_none(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    settings = await setup.service.update({"subarea_mode": "label", "subarea_color": "", "category_labels": True})
    assert settings.get(SettingsMemberKey.SUBAREA_MODE) is EnumSubareaMode.LABEL
    assert settings.get(SettingsMemberKey.SUBAREA_COLOR) is None
    assert source_file.entry(SETTINGS, "main") == {"subarea_mode": "label", "category_labels": True}
    assert setup.notified == 1


async def test_update_with_unknown_key_changes_nothing(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    with pytest.raises(ErrorRule) as info:
        await setup.service.update({"show_counts": False, "collapsed": True})
    assert info.value.code == "key_invalid"
    assert source_file.entry(SETTINGS, "main") is None


def test_preview_area_to_label_counts_devices_and_saves_nothing(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    assert setup.service.preview({"subarea_mode": "label"}) == [
        "1 Unterbereich wird in HA als Bereich gelöscht und als Label abgebildet; "
        "1 Gerät kommt in seinen Hauptbereich."]
    assert source_file.entry(SETTINGS, "main") is None


def test_preview_rename_shows_example(source_file: SourceFile) -> None:
    assert Setup(source_file).service.preview({"subarea_mode": "own_name"}) == [
        "1 Bereich in HA wird umbenannt, z. B. „Schlafzimmer · Bett“ → „Bett“ (bei gleichen Namen mit Zähler)."]


def test_preview_label_flags(source_file: SourceFile) -> None:
    assert Setup(source_file).service.preview({"person_labels": False, "category_labels": True}) == [
        "1 Personen-Label wird aus HA entfernt.",
        "Kategorien-Labels werden in HA angelegt und an die Geräte gehängt."]


def test_preview_without_change_is_empty(source_file: SourceFile) -> None:
    assert Setup(source_file).service.preview({"subarea_mode": "prefixed", "show_counts": False}) == []


async def test_api_preview_and_save_use_todays_format(source_file: SourceFile) -> None:
    connection = ConnectionTest()
    api = ApiSettings(service_settings=Setup(source_file).service)
    await api.preview(connection, {"id": 1, "settings": {"category_labels": True}})
    await api.update(connection, {"id": 2, "settings": {"show_counts": False}})
    assert connection.results == [
        (1, {"changes": ["Kategorien-Labels werden in HA angelegt und an die Geräte gehängt."]}),
        (2, {"subarea_mode": "prefixed", "subarea_color": None, "person_labels": True,
             "category_labels": False, "category_color": None, "show_counts": False})]


def test_api_commands() -> None:
    assert sorted(name for name, _, _ in api_commands(ApiSettings)) == ["settings/preview", "settings/save"]
