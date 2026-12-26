"""Tests für SyncLabel.

Test-Registries aus ``test_item_label``, ``test_item_person`` und
``test_item_device__save_load_adapter``.
"""

from dataclasses import replace
from typing import Any

from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.converter import JsonValueType
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.area import SaveLoadAdapterSubArea
from custom_components.device_manager.python.items.category import SaveLoadAdapterCategory
from custom_components.device_manager.python.items.device import SaveLoadAdapterDevice
from custom_components.device_manager.python.items.label import SaveLoadAdapterLabel
from custom_components.device_manager.python.items.label.item_label__sync import SyncLabel
from custom_components.device_manager.python.items.person import SaveLoadAdapterPerson
from custom_components.device_manager.python.items.settings import SaveLoadAdapterSettings
from tests.python.items.device.test_item_device__save_load_adapter import HUE, ConfigEntriesTest, DeviceRegistryTest
from tests.python.items.label.test_item_label import LabelEntryTest, LabelRegistryTest
from tests.python.items.person.test_item_person import StateMachineTest, StateTest

MANAGED = EnumSourceFileSection.MANAGED_LABELS
PLUG = replace(HUE, id="plug1", name="Stecker", labels=set())


class Setup:
    """Geräte ``hue1`` und ``plug1``, Personen Marc und Anna, ein normales Label „Urlaub“ an ``hue1``."""

    def __init__(self,
                 source_file: SourceFile,
                 labels: list[LabelEntryTest] | None = None) -> None:
        self.source_file = source_file
        self.labels = LabelRegistryTest(labels or [LabelEntryTest("urlaub", "Urlaub")])
        self.devices = DeviceRegistryTest([replace(HUE, labels={"urlaub"}), PLUG])
        self.states = StateMachineTest([StateTest("person.marc", {"id": "p_marc", "friendly_name": "Marc"}),
                                        StateTest("person.anna", {"id": "p_anna", "friendly_name": "Anna"})])
        self.label_adapter = SaveLoadAdapterLabel(label_registry=self.labels,
                                                  source_file=source_file)
        self.sync = SyncLabel(save_load_adapter_label=self.label_adapter,
                              save_load_adapter_device=SaveLoadAdapterDevice(device_registry=self.devices,
                                                                             config_entries=ConfigEntriesTest(),
                                                                             config_entry_id="dm_entry",
                                                                             source_file=source_file,
                                                                             conflict_guard=ConflictGuard(limit=5,
                                                                                                          window_seconds=30)),
                              save_load_adapter_person=SaveLoadAdapterPerson(states=self.states,
                                                                             is_started=lambda: True,
                                                                             source_file=source_file),
                              save_load_adapter_category=SaveLoadAdapterCategory(source_file=source_file),
                              save_load_adapter_sub_area=SaveLoadAdapterSubArea(source_file=source_file),
                              save_load_adapter_settings=SaveLoadAdapterSettings(source_file=source_file))

    def settings(self, **values: Any) -> None:
        self.source_file.set_values(EnumSourceFileSection.SETTINGS, "main", values)

    def device(self, device_id: str, **values: Any) -> None:
        self.source_file.set_values(EnumSourceFileSection.DEVICES, device_id, values)

    def device_labels(self, device_id: str) -> set[str]:
        return set(self.devices.entries[device_id].labels)

    def snapshot(self) -> tuple[object, ...]:
        return (dict(self.labels.labels), dict(self.devices.entries), self.source_file.section(MANAGED))


def _with_marc(source_file: SourceFile, **settings: Any) -> Setup:
    setup = Setup(source_file)
    setup.settings(person_labels=True, **settings)
    setup.device("hue1", person_id="p_marc")
    return setup


async def test_person_label_created_attached_and_idempotent(source_file: SourceFile) -> None:
    setup = _with_marc(source_file)
    await setup.sync.run()
    assert setup.labels.labels["marc"] == LabelEntryTest("marc", "Marc", "mdi:account", None,
                                                         "Device Manager: Personenlabel")
    assert source_file.entry(MANAGED, "marc") == {"managed_kind": "person",
                                                  "managed_target_id": "p_marc",
                                                  "created": True}
    assert setup.device_labels("hue1") == {"urlaub", "marc"}
    assert setup.device_labels("plug1") == set()
    before = setup.snapshot()
    await setup.sync.run()
    assert setup.snapshot() == before


async def test_switched_off_deletes_created_label(source_file: SourceFile) -> None:
    setup = _with_marc(source_file)
    await setup.sync.run()
    setup.settings(person_labels=False)
    await setup.sync.run()
    assert "marc" not in setup.labels.labels
    assert source_file.entry(MANAGED, "marc") is None


async def test_adopted_label_is_released_not_deleted(source_file: SourceFile) -> None:
    setup = Setup(source_file, [LabelEntryTest("marc", "Marcus", description="Device Manager: Personenlabel")])
    source_file.set_values(MANAGED, "marc", {"managed_kind": "person", "managed_target_id": "p_marc",
                                             "created": False})
    setup.devices.entries["hue1"] = replace(setup.devices.entries["hue1"], labels={"marc"})
    await setup.sync.run()
    assert setup.labels.labels["marc"] == LabelEntryTest("marc", "Marcus")
    assert source_file.entry(MANAGED, "marc") is None
    assert setup.device_labels("hue1") == set()


async def test_adopted_label_keeps_name_and_user_description(source_file: SourceFile) -> None:
    setup = Setup(source_file, [LabelEntryTest("marc", "Marcus", description="Meins")])
    setup.settings(person_labels=True)
    setup.device("hue1", person_id="p_marc")
    source_file.set_values(MANAGED, "marc", {"managed_kind": "person", "managed_target_id": "p_marc",
                                             "created": False})
    await setup.sync.run()
    assert setup.labels.labels["marc"] == LabelEntryTest("marc", "Marcus", "mdi:account", None, "Meins")
    assert setup.device_labels("hue1") == {"urlaub", "marc"}


async def test_name_taken_by_normal_label_gets_counter(source_file: SourceFile) -> None:
    setup = Setup(source_file, [LabelEntryTest("x", "Marc")])
    setup.settings(person_labels=True)
    setup.device("hue1", person_id="p_marc")
    await setup.sync.run()
    assert setup.labels.labels["marc_2"].name == "Marc 2"


async def test_swapped_person_names_rename_in_two_steps(source_file: SourceFile) -> None:
    setup = _with_marc(source_file)
    setup.device("plug1", person_id="p_anna")
    await setup.sync.run()
    setup.states.states = [StateTest("person.marc", {"id": "p_marc", "friendly_name": "Anna"}),
                           StateTest("person.anna", {"id": "p_anna", "friendly_name": "Marc"})]
    await setup.sync.run()
    assert setup.labels.labels["marc"].name == "Anna"
    assert setup.labels.labels["anna"].name == "Marc"


async def test_stale_entry_is_discarded_and_label_created_again(source_file: SourceFile) -> None:
    setup = _with_marc(source_file)
    source_file.set_values(MANAGED, "weg", {"managed_kind": "person", "managed_target_id": "p_marc",
                                            "created": True})
    await setup.sync.run()
    assert source_file.entry(MANAGED, "weg") is None
    assert setup.device_labels("hue1") == {"urlaub", "marc"}


async def test_category_chain_follows_ha_label_and_color(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.settings(category_labels=True, category_color="green")
    categories: dict[str, dict[str, JsonValueType]] = {
        "licht": {"name": "Licht", "icon": "mdi:lamp", "parent_id": None, "position": 0},
        "decke": {"name": "Decke", "icon": "mdi:ceiling-light", "parent_id": "licht", "position": 0, "ha_label": False}}
    for category_id, values in categories.items():
        source_file.set_values(EnumSourceFileSection.CATEGORIES, category_id, values)
    setup.device("hue1", category_id="decke")
    await setup.sync.run()
    assert setup.labels.labels["licht"] == LabelEntryTest("licht", "Licht", "mdi:lamp", "green",
                                                          "Device Manager: Kategorielabel")
    assert "decke" not in setup.labels.labels
    assert setup.device_labels("hue1") == {"urlaub", "licht"}


async def test_sub_area_label_only_in_label_mode(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.settings(subarea_mode="label", subarea_color="blue")
    source_file.set_values(EnumSourceFileSection.SUB_AREAS, "s1", {"parent_id": "kueche", "name": "Insel"})
    setup.device("plug1", sub_area_id="s1")
    await setup.sync.run()
    assert setup.labels.labels["insel"] == LabelEntryTest("insel", "Insel", "mdi:texture-box", "blue",
                                                          "Device Manager: Unterbereichslabel")
    assert setup.device_labels("plug1") == {"insel"}
    setup.settings(subarea_mode="prefixed")
    await setup.sync.run()
    assert "insel" not in setup.labels.labels


async def test_released_label_and_new_label_on_same_device_in_one_run(source_file: SourceFile) -> None:
    """Schritt 1 und 5 ändern dasselbe Geräteobjekt; Schritt 5 sieht die Freigabe."""
    setup = Setup(source_file, [LabelEntryTest("marc", "Marcus")])
    source_file.set_values(MANAGED, "marc", {"managed_kind": "person", "managed_target_id": "p_marc",
                                             "created": False})
    setup.devices.entries["hue1"] = replace(setup.devices.entries["hue1"], labels={"marc"})
    setup.settings(person_labels=True)
    setup.device("hue1", person_id="p_anna")
    await setup.sync.run()
    assert setup.device_labels("hue1") == {"anna"}


async def test_deleted_label_is_not_written_back_with_new_label(source_file: SourceFile) -> None:
    """Wie HA nimmt die Test-Registry ein gelöschtes Label von den Geräten; Schritt 5 lädt danach neu."""
    setup = _with_marc(source_file)
    await setup.sync.run()
    delete = setup.labels.async_delete

    def delete_like_ha(label_id: str) -> None:
        delete(label_id)
        for device_id, entry in setup.devices.entries.items():
            setup.devices.entries[device_id] = replace(entry, labels=entry.labels - {label_id})

    setup.labels.async_delete = delete_like_ha  # type: ignore[method-assign]
    setup.device("hue1", person_id="p_anna")
    await setup.sync.run()
    assert setup.device_labels("hue1") == {"urlaub", "anna"}


async def test_existing_label_keeps_name_and_next_moves_up(source_file: SourceFile) -> None:
    """Das neue Ziel hat die kleinere ID und stünde nach ID vorn; Ziffern rücken erst nach, wenn der erste wegfällt."""
    setup = Setup(source_file)
    setup.settings(subarea_mode="label")
    for sub_area_id, parent_id in (("s2", "keller"), ("s1", "dach")):
        source_file.set_values(EnumSourceFileSection.SUB_AREAS, sub_area_id,
                               {"parent_id": parent_id, "name": "Abstellraum"})
    setup.device("hue1", sub_area_id="s2")
    await setup.sync.run()
    setup.device("plug1", sub_area_id="s1")
    await setup.sync.run()
    assert setup.labels.labels["abstellraum"].name == "Abstellraum"
    assert setup.labels.labels["abstellraum_2"].name == "Abstellraum 2"
    assert setup.device_labels("hue1") == {"urlaub", "abstellraum"}
    assert setup.device_labels("plug1") == {"abstellraum_2"}
    before = setup.snapshot()
    await setup.sync.run()
    assert setup.snapshot() == before
    setup.device("hue1", sub_area_id=None)
    await setup.sync.run()
    assert "abstellraum" not in setup.labels.labels
    assert setup.labels.labels["abstellraum_2"].name == "Abstellraum"


async def test_new_person_label_does_not_displace_category_label(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.settings(category_labels=True, person_labels=True)
    source_file.set_values(EnumSourceFileSection.CATEGORIES, "c1",
                           {"name": "Marc", "icon": "mdi:lamp", "parent_id": None, "position": 0})
    setup.device("hue1", category_id="c1")
    await setup.sync.run()
    setup.device("plug1", person_id="p_marc")
    await setup.sync.run()
    assert setup.labels.labels["marc"].name == "Marc"
    assert setup.device_labels("hue1") == {"urlaub", "marc"}
    assert setup.device_labels("plug1") == {"marc_2"}


async def test_renamed_person_counts_as_new(source_file: SourceFile) -> None:
    setup = _with_marc(source_file)
    setup.device("plug1", person_id="p_anna")
    await setup.sync.run()
    setup.states.states = [StateTest("person.marc", {"id": "p_marc", "friendly_name": "Marc"}),
                           StateTest("person.anna", {"id": "p_anna", "friendly_name": "Marc"})]
    await setup.sync.run()
    assert setup.labels.labels["marc"].name == "Marc"
    assert setup.labels.labels["anna"].name == "Marc 2"
