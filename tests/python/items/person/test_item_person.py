"""Tests für ItemPerson und SaveLoadAdapterPerson (Class Scheme.md, 2.7).

``source_file`` ist die Fixture aus ``tests/conftest.py``; HA ersetzt eine
Test-StateMachine, die das Protocol ``StateMachine`` strukturell erfüllt.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

import pytest

from custom_components.device_manager.python.framework.error import ErrorNotFound
from custom_components.device_manager.python.framework.item import EnumMemberSource
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.person import ItemPerson, PersonMemberKey, SaveLoadAdapterPerson

PERSONS = EnumSourceFileSection.PERSONS


@dataclass(frozen=True)
class StateTest:
    """Zustand einer Entität wie ``homeassistant.core.State``, nur lesend."""

    entity_id: str
    attributes: Mapping[str, Any] = field(default_factory=dict)


class StateMachineTest:
    """Liefert feste Zustände; merkt sich die abgefragte Domäne."""

    def __init__(self, states: list[StateTest]) -> None:
        self.states = states
        self.domains: list[str] = []

    def async_all(self, domain_filter: str) -> Sequence[StateTest]:
        self.domains.append(domain_filter)
        return self.states


ANNA = StateTest("person.anna", {"id": "p_anna",
                                 "friendly_name": "Anna",
                                 "icon": "mdi:face-woman",
                                 "entity_picture": "/pic/anna.jpg"})
BEN = StateTest("person.ben")


def _adapter(source_file: SourceFile,
             states: list[StateTest],
             started: bool = True) -> SaveLoadAdapterPerson:
    return SaveLoadAdapterPerson(states=StateMachineTest(states),
                                 is_started=lambda: started,
                                 source_file=source_file)


def _person(icon: str | None,
            own_icon: str | None) -> ItemPerson:
    return ItemPerson(id="p",
                      name="P",
                      picture=None,
                      icon=icon,
                      color=None,
                      own_icon=own_icon)


@pytest.mark.parametrize(("icon", "own_icon", "shown"), [("mdi:ha", "mdi:own", "mdi:own"),
                                                         ("mdi:ha", None, "mdi:ha"),
                                                         (None, None, None)])
def test_display_icon_own_then_ha_then_none(icon: str | None,
                                            own_icon: str | None,
                                            shown: str | None) -> None:
    assert _person(icon, own_icon).display_icon == shown


def test_load_reads_ha_attributes_and_missing_entry_gives_none(source_file: SourceFile) -> None:
    person = _adapter(source_file, [ANNA]).load("p_anna")
    assert person.get(PersonMemberKey.NAME) == "Anna"
    assert person.get(PersonMemberKey.ICON) == "mdi:face-woman"
    assert person.get(PersonMemberKey.PICTURE) == "/pic/anna.jpg"
    assert person.get(PersonMemberKey.COLOR) is None
    assert person.get(PersonMemberKey.OWN_ICON) is None


def test_person_without_attributes_uses_entity_id(source_file: SourceFile) -> None:
    person = _adapter(source_file, [BEN]).load("person.ben")
    assert person.get(PersonMemberKey.NAME) == "person.ben"
    assert person.get(PersonMemberKey.ICON) is None


def test_load_reads_our_entry(source_file: SourceFile) -> None:
    source_file.set_values(PERSONS, "p_anna", {"color": "red", "own_icon": "mdi:star"})
    person = _adapter(source_file, [ANNA]).load("p_anna")
    assert person.get(PersonMemberKey.COLOR) == "red"
    assert person.display_icon == "mdi:star"


def test_unknown_person_is_not_found(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, [ANNA])
    assert adapter.exists("p_anna")
    assert not adapter.exists("p_gone")
    with pytest.raises(ErrorNotFound):
        adapter.load("p_gone")


def test_load_all_asks_only_person_domain(source_file: SourceFile) -> None:
    states = StateMachineTest([ANNA, BEN])
    adapter = SaveLoadAdapterPerson(states=states,
                                    is_started=lambda: True,
                                    source_file=source_file)
    assert [person.id for person in adapter.load_all()] == ["p_anna", "person.ben"]
    assert set(states.domains) == {"person"}


def test_save_writes_only_our_changes(source_file: SourceFile) -> None:
    adapter = _adapter(source_file, [ANNA])
    person = adapter.load("p_anna")
    person.set(PersonMemberKey.COLOR, "blue")
    adapter.save(person)
    assert source_file.entry(PERSONS, "p_anna") == {"color": "blue"}
    assert not person.changes(EnumMemberSource.DM)


def test_save_removes_entry_when_both_values_empty(source_file: SourceFile) -> None:
    source_file.set_values(PERSONS, "p_anna", {"color": "red"})
    adapter = _adapter(source_file, [ANNA])
    person = adapter.load("p_anna")
    person.set(PersonMemberKey.COLOR, None)
    adapter.save(person)
    assert source_file.entry(PERSONS, "p_anna") is None


def test_load_or_new_for_person_not_yet_shown(source_file: SourceFile) -> None:
    source_file.set_values(PERSONS, "p_new", {"color": "red"})
    adapter = _adapter(source_file, [ANNA])
    person = adapter.load_or_new("p_new")
    assert person.get(PersonMemberKey.NAME) == "p_new"
    assert person.get(PersonMemberKey.PICTURE) is None
    assert person.get(PersonMemberKey.COLOR) == "red"
    assert adapter.load_or_new("p_anna").get(PersonMemberKey.NAME) == "Anna"


def test_stored_ids_and_discard_by_id(source_file: SourceFile) -> None:
    source_file.set_values(PERSONS, "p_anna", {"color": "red"})
    source_file.set_values(PERSONS, "p_gone", {"own_icon": "mdi:star"})
    adapter = _adapter(source_file, [ANNA])
    assert adapter.stored_ids() == ["p_anna", "p_gone"]
    adapter.discard("p_gone")
    assert adapter.stored_ids() == ["p_anna"]


@pytest.mark.parametrize("started", [True, False])
def test_ready_follows_injected_function(source_file: SourceFile,
                                         started: bool) -> None:
    assert _adapter(source_file, [], started).ready is started
