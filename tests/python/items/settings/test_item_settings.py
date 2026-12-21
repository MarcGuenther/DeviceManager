"""Tests für ItemSettings und SaveLoadAdapterSettings (Class Scheme.md, 2.2).

``source_file`` ist die Fixture aus ``tests/conftest.py``.
"""

import pytest

from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorSource
from custom_components.device_manager.python.framework.item import EnumMemberSource
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.settings import (EnumSubareaMode,
                                                                    SaveLoadAdapterSettings,
                                                                    SettingsMemberKey)

SETTINGS = EnumSourceFileSection.SETTINGS


@pytest.mark.parametrize(("mode", "are_areas"), [(EnumSubareaMode.PREFIXED, True),
                                                 (EnumSubareaMode.OWN_NAME, True),
                                                 (EnumSubareaMode.LABEL, False),
                                                 (EnumSubareaMode.NONE, False)])
def test_subareas_are_areas(source_file: SourceFile,
                            mode: EnumSubareaMode,
                            are_areas: bool) -> None:
    settings = SaveLoadAdapterSettings(source_file=source_file).load_main()
    settings.set(SettingsMemberKey.SUBAREA_MODE, mode)
    assert settings.subareas_are_areas is are_areas


def test_missing_entry_gives_defaults(source_file: SourceFile) -> None:
    settings = SaveLoadAdapterSettings(source_file=source_file).load_main()
    assert settings.id == "main"
    assert settings.get(SettingsMemberKey.SUBAREA_MODE) is EnumSubareaMode.PREFIXED
    assert settings.get(SettingsMemberKey.SUBAREA_COLOR) is None
    assert settings.get(SettingsMemberKey.PERSON_LABELS) is True
    assert settings.get(SettingsMemberKey.CATEGORY_LABELS) is False
    assert settings.get(SettingsMemberKey.CATEGORY_COLOR) is None
    assert settings.get(SettingsMemberKey.SHOW_COUNTS) is True


def test_load_reads_stored_values(source_file: SourceFile) -> None:
    source_file.set_values(SETTINGS, "main", {"subarea_mode": "label",
                                              "category_labels": True})
    settings = SaveLoadAdapterSettings(source_file=source_file).load_main()
    assert settings.get(SettingsMemberKey.SUBAREA_MODE) is EnumSubareaMode.LABEL
    assert settings.get(SettingsMemberKey.CATEGORY_LABELS) is True
    assert settings.get(SettingsMemberKey.SHOW_COUNTS) is True


@pytest.mark.parametrize("values", [{"subarea_mode": "weird"},
                                    {"show_counts": None},
                                    {"person_labels": 1}])
def test_invalid_values_are_data_invalid(source_file: SourceFile,
                                         values: dict[str, str | int | None]) -> None:
    source_file.set_values(SETTINGS, "main", dict(values))
    with pytest.raises(ErrorSource) as caught:
        SaveLoadAdapterSettings(source_file=source_file).load_main()
    assert caught.value.code == "data_invalid"


def test_only_main_exists(source_file: SourceFile) -> None:
    adapter = SaveLoadAdapterSettings(source_file=source_file)
    assert adapter.exists("main")
    assert not adapter.exists("other")
    with pytest.raises(ErrorNotFound):
        adapter.load("other")
    assert [settings.id for settings in adapter.load_all()] == ["main"]


def test_save_writes_only_changes(source_file: SourceFile) -> None:
    adapter = SaveLoadAdapterSettings(source_file=source_file)
    settings = adapter.load_main()
    adapter.save(settings)
    assert source_file.entry(SETTINGS, "main") is None
    settings.set(SettingsMemberKey.SUBAREA_MODE, EnumSubareaMode.NONE)
    settings.set(SettingsMemberKey.CATEGORY_COLOR, "red")
    adapter.save(settings)
    assert source_file.entry(SETTINGS, "main") == {"subarea_mode": "none",
                                                   "category_color": "red"}
    assert not settings.changes(EnumMemberSource.DM)
