"""Tests für ServiceLabel, ApiLabel und ListenerLabel (Class Scheme.md, 2.8).

Test-LabelRegistry aus ``test_item_label``, Test-StateMachine aus
``test_item_person``, Test-Notifier, -Verbindung und -Bus aus den
vorhandenen Tests.
"""

import asyncio
from collections.abc import Coroutine
from typing import Any

import pytest

from custom_components.device_manager.python.framework.listener import Listener
from custom_components.device_manager.python.framework.api import api_commands
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.area import SaveLoadAdapterSubArea
from custom_components.device_manager.python.items.category import SaveLoadAdapterCategory
from custom_components.device_manager.python.items.label import LabelMemberKey, SaveLoadAdapterLabel
from custom_components.device_manager.python.items.label.item_label__api import ApiLabel
from custom_components.device_manager.python.items.label.item_label__listener import ListenerLabel
from custom_components.device_manager.python.items.label.item_label__service import ServiceLabel
from custom_components.device_manager.python.items.person import SaveLoadAdapterPerson
from tests.python.framework.notifier.test_notifier import NotifierTest
from tests.python.items.floor.test_item_floor__service import ConnectionTest, EventBusTest
from tests.python.items.label.test_item_label import LabelEntryTest, LabelRegistryTest
from tests.python.items.person.test_item_person import StateMachineTest, StateTest

MANAGED = EnumSourceFileSection.MANAGED_LABELS
MARC = LabelEntryTest("marc", "Marc", "mdi:account", None, "Device Manager: Personenlabel")
URLAUB = LabelEntryTest("urlaub", "Urlaub")


class Setup:
    """Registry, Datei, Service und ein Protokoll der Rahmen-Läufe."""

    def __init__(self, source_file: SourceFile) -> None:
        self.registry = LabelRegistryTest([MARC, URLAUB])
        self.source_file = source_file
        source_file.set_values(MANAGED,
                               "marc",
                               {"managed_kind": "person", "managed_target_id": "p_marc", "created": True})
        self.notifier = NotifierTest()
        self.notified = 0
        persons = SaveLoadAdapterPerson(states=StateMachineTest([StateTest("person.marc", {"id": "p_marc",
                                                                                           "friendly_name": "Marc"})]),
                                        is_started=lambda: True,
                                        source_file=source_file)
        self.service = ServiceLabel(lock=asyncio.Lock(),
                                    syncs=(),
                                    notify_updated=self._notify,
                                    save_load_adapter_label=SaveLoadAdapterLabel(label_registry=self.registry,
                                                                                 source_file=source_file),
                                    save_load_adapter_person=persons,
                                    save_load_adapter_category=SaveLoadAdapterCategory(source_file=source_file),
                                    save_load_adapter_sub_area=SaveLoadAdapterSubArea(source_file=source_file),
                                    notifier=self.notifier)

    def _notify(self) -> None:
        self.notified += 1


async def test_create_with_used_name_gets_counter(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    label = await setup.service.create(name="urlaub", icon=None, color="red", description="  ")
    assert label.get(LabelMemberKey.NAME) == "urlaub (2)"
    assert label.get(LabelMemberKey.DESCRIPTION) is None
    assert setup.notified == 1


async def test_update_sets_values_and_counts_only_other_labels(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.update("urlaub", {"name": "Marc", "color": "blue", "description": " Reise "})
    assert setup.registry.labels["urlaub"] == LabelEntryTest("urlaub", "Marc (2)", None, "blue", "Reise")


async def test_update_with_unknown_key_changes_nothing(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    with pytest.raises(ErrorRule) as info:
        await setup.service.update("urlaub", {"color": "blue", "level": 1})
    assert info.value.code == "key_invalid"
    assert setup.registry.labels["urlaub"] == URLAUB


async def test_managed_label_is_protected(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    for change in (setup.service.update("marc", {"color": "red"}), setup.service.delete("marc")):
        with pytest.raises(ErrorRule) as info:
            await change
        assert info.value.code == "protected"
    assert setup.registry.labels["marc"] == MARC


async def test_delete_removes_normal_label(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.delete("urlaub")
    assert "urlaub" not in setup.registry.labels
    with pytest.raises(ErrorNotFound):
        await setup.service.delete("urlaub")


async def test_handle_removed_managed_discards_and_notifies_with_name(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    del setup.registry.labels["marc"]
    await setup.service.handle_removed("marc")
    assert source_file.entry(MANAGED, "marc") is None
    title, message = setup.notifier.open["device_manager_label_marc"]
    assert title == "Device Manager: Label wiederhergestellt"
    assert "„Marc“" in message
    assert "Personen als Labels" in message


async def test_handle_removed_target_gone_uses_id(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    source_file.set_values(MANAGED,
                           "kueche",
                           {"managed_kind": "category", "managed_target_id": "c_weg", "created": True})
    await setup.service.handle_removed("kueche")
    assert "„c_weg“" in setup.notifier.open["device_manager_label_kueche"][1]


async def test_handle_removed_normal_label_changes_nothing_and_skips_syncs(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    await setup.service.handle_removed("urlaub")
    assert not setup.notifier.open
    assert setup.notified == 0


async def test_api_create_answers_with_label_id(source_file: SourceFile) -> None:
    connection = ConnectionTest()
    await ApiLabel(service_label=Setup(source_file).service).create(connection,
                                                                    {"id": 1, "name": "Keller", "icon": ""})
    assert connection.results == [(1, {"label_id": "keller"})]


async def test_api_update_translates_old_format(source_file: SourceFile) -> None:
    setup = Setup(source_file)
    setup.registry.labels["urlaub"] = LabelEntryTest("urlaub", "Urlaub", "mdi:beach", "red", "Text")
    connection = ConnectionTest()
    await ApiLabel(service_label=setup.service).update(connection,
                                                       {"id": 2, "label_id": "urlaub", "icon": None,
                                                        "color": "", "description": ""})
    assert connection.results == [(2, None)]
    assert setup.registry.labels["urlaub"] == LabelEntryTest("urlaub", "Urlaub", "mdi:beach", None, None)


async def test_api_delete_answers_error_code(source_file: SourceFile) -> None:
    connection = ConnectionTest()
    await ApiLabel(service_label=Setup(source_file).service).delete(connection, {"id": 3, "label_id": "marc"})
    assert [(msg_id, code) for msg_id, code, _ in connection.errors] == [(3, "protected")]


def test_api_commands() -> None:
    assert sorted(name for name, _, _ in api_commands(ApiLabel)) == ["label/create", "label/delete", "label/update"]


async def test_listener_calls_handle_removed_delayed_only_on_remove(source_file: SourceFile,
                                                                    monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(Listener, "_DELAY", 0.01)
    setup = Setup(source_file)
    bus = EventBusTest()
    tasks: list[asyncio.Task[None]] = []

    def create_task(coro: Coroutine[Any, Any, None]) -> object:
        task = asyncio.create_task(coro)
        tasks.append(task)
        return task
    listener = ListenerLabel(create_task=create_task,
                             bus=bus,
                             service_label=setup.service)
    listener.start()
    bus.fire("label_registry_updated", {"action": "update", "label_id": "urlaub"})
    bus.fire("label_registry_updated", {"action": "remove", "label_id": "marc"})
    await asyncio.sleep(0.05)
    await asyncio.gather(*tasks)
    assert len(tasks) == 1
    assert "device_manager_label_marc" in setup.notifier.open
    listener.stop()
    assert not bus.listeners
