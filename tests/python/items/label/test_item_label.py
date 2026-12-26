"""Tests für ItemLabel und SaveLoadAdapterLabel.

``source_file`` ist die Fixture aus ``tests/conftest.py``; HA ersetzt eine
Test-LabelRegistry, die das Protocol ``LabelRegistry`` strukturell erfüllt;
wie HA wirft sie ``ValueError`` bei vergebenem Namen.
"""

from collections.abc import Iterable
from dataclasses import dataclass, replace

import pytest

from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule, ErrorSource
from custom_components.device_manager.python.framework.item import EnumMemberSource
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.label import (EnumManagedLabelKind,
                                                                 ItemLabel,
                                                                 LabelMemberKey,
                                                                 SaveLoadAdapterLabel)

MANAGED = EnumSourceFileSection.MANAGED_LABELS
PERSON = EnumManagedLabelKind.PERSON


@dataclass(frozen=True)
class LabelEntryTest:
    """Label wie ``homeassistant.helpers.label_registry.LabelEntry``."""

    label_id: str
    name: str
    icon: str | None = None
    color: str | None = None
    description: str | None = None


class LabelRegistryTest:
    """Labels im Speicher; merkt sich die Aufrufe von ``async_update``."""

    def __init__(self, labels: list[LabelEntryTest]) -> None:
        self.labels = {label.label_id: label for label in labels}
        self.updates: list[str] = []

    def async_get_label(self, label_id: str) -> LabelEntryTest | None:
        return self.labels.get(label_id)

    def async_list_labels(self) -> Iterable[LabelEntryTest]:
        return list(self.labels.values())

    def async_create(self,
                     name: str,
                     *,
                     color: str | None = None,
                     icon: str | None = None,
                     description: str | None = None) -> LabelEntryTest:
        self._check_name_free(name, None)
        entry = LabelEntryTest(name.lower().replace(" ", "_"), name, icon, color, description)
        self.labels[entry.label_id] = entry
        return entry

    def async_update(self,
                     label_id: str,
                     *,
                     color: str | None = None,
                     description: str | None = None,
                     icon: str | None = None,
                     name: str = "") -> LabelEntryTest:
        self._check_name_free(name, label_id)
        self.updates.append(label_id)
        entry = replace(self.labels[label_id], name=name, icon=icon, color=color, description=description)
        self.labels[label_id] = entry
        return entry

    def async_delete(self, label_id: str) -> None:
        del self.labels[label_id]

    def _check_name_free(self,
                         name: str,
                         label_id: str | None) -> None:
        if any(label.name == name and label.label_id != label_id for label in self.labels.values()):
            raise ValueError(f"name {name} already in use")


ANNA = LabelEntryTest("anna", "Anna", "mdi:account", "red", "Device Manager: Personenlabel")
URLAUB = LabelEntryTest("urlaub", "Urlaub", description="Mein Text")


def _adapter(source_file: SourceFile) -> tuple[SaveLoadAdapterLabel, LabelRegistryTest]:
    registry = LabelRegistryTest([ANNA, URLAUB])
    source_file.set_values(MANAGED,
                           "anna",
                           {"managed_kind": "person", "managed_target_id": "p_anna", "created": True})
    return SaveLoadAdapterLabel(label_registry=registry,
                                source_file=source_file), registry


def _label(description: str | None) -> ItemLabel:
    return ItemLabel(id="x",
                     name="X",
                     icon=None,
                     color=None,
                     description=description,
                     managed_kind=None,
                     managed_target_id=None,
                     created=False)


@pytest.mark.parametrize(("description", "own"), [("Device Manager: Personenlabel", True),
                                                  ("Mein Text", False),
                                                  (None, False)])
def test_has_own_description(description: str | None,
                             own: bool) -> None:
    assert _label(description).has_own_description is own


@pytest.mark.parametrize(("name", "code"), [("  ", "name_empty"),
                                            ("x" * 51, "name_too_long")])
def test_rename_checks_rules(name: str,
                             code: str) -> None:
    with pytest.raises(ErrorRule) as info:
        _label(None).rename(name)
    assert info.value.code == code


def test_manage_and_release_set_all_dm_members() -> None:
    label = _label(None)
    label.manage(PERSON, "p_anna", True)
    assert label.is_managed
    assert label.get(LabelMemberKey.MANAGED_TARGET_ID) == "p_anna"
    label.release()
    assert not label.is_managed
    assert label.get(LabelMemberKey.CREATED) is False
    assert not label.changes(EnumMemberSource.DM)


def test_load_combines_registry_and_file(source_file: SourceFile) -> None:
    adapter, _ = _adapter(source_file)
    anna = adapter.load("anna")
    assert anna.get(LabelMemberKey.NAME) == "Anna"
    assert anna.get(LabelMemberKey.MANAGED_KIND) is PERSON
    assert anna.get(LabelMemberKey.CREATED) is True
    assert not adapter.load("urlaub").is_managed


def test_unknown_label_is_not_found(source_file: SourceFile) -> None:
    adapter, _ = _adapter(source_file)
    assert not adapter.exists("keller")
    with pytest.raises(ErrorNotFound):
        adapter.load("keller")


def test_invalid_file_entry_is_data_invalid(source_file: SourceFile) -> None:
    adapter, _ = _adapter(source_file)
    source_file.set_values(MANAGED,
                           "anna",
                           {"managed_kind": "unbekannt"})
    with pytest.raises(ErrorSource) as info:
        adapter.load("anna")
    assert info.value.code == "data_invalid"


def test_load_managed_and_stored_ids(source_file: SourceFile) -> None:
    adapter, _ = _adapter(source_file)
    source_file.set_values(MANAGED,
                           "weg",
                           {"managed_kind": "category", "managed_target_id": "c", "created": True})
    assert [label.id for label in adapter.load_managed()] == ["anna"]
    assert adapter.stored_ids() == ["anna", "weg"]


def test_save_writes_ha_values(source_file: SourceFile) -> None:
    adapter, registry = _adapter(source_file)
    label = adapter.load("urlaub")
    label.rename(" Ferien ")
    label.set(LabelMemberKey.COLOR, "blue")
    adapter.save(label)
    assert registry.labels["urlaub"] == LabelEntryTest("urlaub", "Ferien", None, "blue", "Mein Text")
    assert source_file.entry(MANAGED, "urlaub") is None


def test_save_without_changes_does_not_call_registry(source_file: SourceFile) -> None:
    adapter, registry = _adapter(source_file)
    adapter.save(adapter.load("urlaub"))
    assert registry.updates == []


def test_save_rejected_by_ha_keeps_changes(source_file: SourceFile) -> None:
    adapter, _ = _adapter(source_file)
    label = adapter.load("urlaub")
    label.rename("Anna")
    with pytest.raises(ErrorSource) as info:
        adapter.save(label)
    assert info.value.code == "ha_rejected"
    assert "„Anna“" in info.value.message
    assert label.changes(EnumMemberSource.HA)


def test_manage_writes_whole_entry(source_file: SourceFile) -> None:
    adapter, registry = _adapter(source_file)
    label = adapter.load("urlaub")
    label.manage(EnumManagedLabelKind.SUB_AREA, "s1", False)
    adapter.save(label)
    assert source_file.entry(MANAGED, "urlaub") == {"managed_kind": "sub_area",
                                                    "managed_target_id": "s1",
                                                    "created": False}
    assert registry.updates == []


def test_release_removes_entry(source_file: SourceFile) -> None:
    adapter, _ = _adapter(source_file)
    label = adapter.load("anna")
    label.release()
    adapter.save(label)
    assert source_file.entry(MANAGED, "anna") is None


def test_create_returns_normal_label_and_drops_old_entry(source_file: SourceFile) -> None:
    adapter, registry = _adapter(source_file)
    source_file.set_values(MANAGED,
                           "kueche",
                           {"managed_kind": "person", "managed_target_id": "alt", "created": True})
    label = adapter.create(name=" Kueche ", icon="mdi:pot", color=None, description=None)
    assert label.id == "kueche"
    assert label.get(LabelMemberKey.NAME) == "Kueche"
    assert not label.is_managed
    assert source_file.entry(MANAGED, "kueche") is None
    assert "kueche" in registry.labels


def test_create_with_used_name_is_ha_rejected(source_file: SourceFile) -> None:
    adapter, _ = _adapter(source_file)
    with pytest.raises(ErrorSource) as info:
        adapter.create(name="Urlaub", icon=None, color=None, description=None)
    assert info.value.code == "ha_rejected"
    assert "„Urlaub“" in info.value.message


def test_remove_deletes_in_registry_and_file(source_file: SourceFile) -> None:
    adapter, registry = _adapter(source_file)
    adapter.remove(adapter.load("anna"))
    assert "anna" not in registry.labels
    assert source_file.entry(MANAGED, "anna") is None


def test_discard_removes_only_entry(source_file: SourceFile) -> None:
    adapter, registry = _adapter(source_file)
    adapter.discard("anna")
    assert "anna" in registry.labels
    assert source_file.entry(MANAGED, "anna") is None
