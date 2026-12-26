"""Tests für ItemEntity und SaveLoadAdapterEntity.

Die Test-Registry erfüllt das Protocol ``EntityRegistry`` strukturell.
"""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest

from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.error import ErrorNotFound, ErrorRule, ErrorSource
from custom_components.device_manager.python.framework.ha import EnumRegistryEntryDisabler
from custom_components.device_manager.python.framework.source import EnumSourceFileSection, SourceFile
from custom_components.device_manager.python.items.entity import EntityMemberKey, SaveLoadAdapterEntity, conflict_key
from custom_components.device_manager.python.items.info import InfoIntegration, InfoOverridden

ENTITIES = EnumSourceFileSection.ENTITIES
KEY = EntityMemberKey
NOW = datetime(2026, 12, 13, 12, tzinfo=UTC)


@dataclass(frozen=True)
class EntityEntryTest:
    """Entität wie ``homeassistant.helpers.entity_registry.RegistryEntry``."""

    id: str
    entity_id: str
    name: str | None = None
    original_name: str | None = None
    icon: str | None = None
    original_icon: str | None = None
    labels: set[str] = field(default_factory=set)
    disabled_by: str | None = None
    hidden_by: str | None = None
    device_id: str | None = None
    entity_category: str | None = None


class EntityRegistryTest:
    """Entitäten im Speicher nach sichtbarer ID; merkt sich die Aufrufe von ``async_update_entity``."""

    def __init__(self, entities: list[EntityEntryTest]) -> None:
        self.entities = {entity.entity_id: entity for entity in entities}
        self.updates: list[tuple[str, dict[str, Any]]] = []
        self.reject = False

    def async_get(self, entity_id: str) -> EntityEntryTest | None:
        if entity_id in self.entities:
            return self.entities[entity_id]
        return next((entry for entry in self.entities.values() if entry.id == entity_id), None)

    def async_update_entity(self,
                            entity_id: str,
                            **values: Any) -> EntityEntryTest:
        if self.reject:
            raise ValueError("ungültig")
        self.updates.append((entity_id, values))
        entry = replace(self.entities[entity_id], **values)
        self.entities[entity_id] = entry
        return entry


TEMP = EntityEntryTest("r1",
                       "sensor.temp",
                       original_name="Temperatur",
                       original_icon="mdi:thermometer",
                       labels={"klima"},
                       device_id="hue1")
LIGHT = EntityEntryTest("r2",
                        "light.flur",
                        name="Flurlicht",
                        hidden_by="user",
                        device_id="own1",
                        entity_category="config")


class Setup:
    def __init__(self, source_file: SourceFile) -> None:
        self.registry = EntityRegistryTest([TEMP, LIGHT])
        self.source_file = source_file
        self.conflict_guard = ConflictGuard(limit=1,
                                            window_seconds=30)
        self.adapter = SaveLoadAdapterEntity(entity_registry=self.registry,
                                             source_file=source_file,
                                             conflict_guard=self.conflict_guard)


@pytest.fixture
def setup(source_file: SourceFile) -> Setup:
    return Setup(source_file)


def test_load_combines_ha_and_file(setup: Setup) -> None:
    setup.source_file.set_values(ENTITIES, "r1", {"device_pinned": True,
                                                  "device_id": {"value": "own1", "original": "hue1"}})
    entity = setup.adapter.load("r1")
    assert entity.exists
    assert entity.get(KEY.ENTITY_ID) == "sensor.temp"
    assert entity.display_name == "Temperatur"
    assert entity.display_icon == "mdi:thermometer"
    assert entity.get(KEY.LABEL_IDS) == frozenset({"klima"})
    assert entity.get(KEY.DEVICE_PINNED)
    assert entity.get(KEY.DEVICE_ID) == InfoOverridden("own1", original="hue1")
    assert entity.home_device_id == "hue1"
    assert entity.get(KEY.ENTITY_CATEGORY) == InfoIntegration(None)
    light = setup.adapter.load("r2")
    assert light.display_name == "Flurlicht"
    assert light.hidden
    assert not light.disabled
    assert not light.get(KEY.DEVICE_PINNED)
    assert light.home_device_id == "own1"
    assert light.get(KEY.ENTITY_CATEGORY) == InfoIntegration("config")


def test_registry_id_only_visible_id_is_not_found(setup: Setup) -> None:
    assert not setup.adapter.exists("sensor.temp")
    with pytest.raises(ErrorNotFound):
        setup.adapter.load("sensor.temp")


def test_disabled_by_becomes_our_enum(setup: Setup) -> None:
    setup.registry.entities["sensor.temp"] = replace(TEMP, disabled_by="device")
    assert setup.adapter.load("r1").get(KEY.DISABLED_BY) is EnumRegistryEntryDisabler.DEVICE
    assert setup.adapter.load("r2").get(KEY.DISABLED_BY) is None


def test_unknown_disabled_by_becomes_unknown_with_warning(setup: Setup, caplog: pytest.LogCaptureFixture) -> None:
    setup.registry.entities["sensor.temp"] = replace(TEMP, disabled_by="neu")
    entity = setup.adapter.load("r1")
    assert entity.get(KEY.DISABLED_BY) is EnumRegistryEntryDisabler.UNKNOWN
    assert entity.disabled
    assert "'neu'" in caplog.text


def test_load_by_entity_ids_and_device(setup: Setup) -> None:
    assert [entity.id for entity in setup.adapter.load_by_entity_ids(["light.flur", "sensor.temp"])] == ["r2", "r1"]
    with pytest.raises(ErrorNotFound):
        setup.adapter.load_by_entity_ids(["sensor.x"])
    assert [entity.id for entity in setup.adapter.load_by_device("own1")] == ["r2"]


def test_entity_only_in_file_does_not_exist_in_ha(setup: Setup) -> None:
    setup.source_file.set_values(ENTITIES, "gone", {"device_pinned": True})
    entity = setup.adapter.load("gone")
    assert not entity.exists
    assert entity.get(KEY.ENTITY_ID) == ""
    assert {entity.id for entity in setup.adapter.load_all()} == {"r1", "r2", "gone"}


def test_invalid_file_data_is_error_source(setup: Setup) -> None:
    setup.source_file.set_values(ENTITIES, "r1", {"device_pinned": "ja"})
    with pytest.raises(ErrorSource) as info:
        setup.adapter.load("r1")
    assert info.value.code == "data_invalid"


def test_move_writes_ha_by_visible_id_and_file(setup: Setup) -> None:
    entity = setup.adapter.load("r1")
    entity.set_info(KEY.DEVICE_ID, "own1")
    entity.set(KEY.DEVICE_PINNED, True)
    entity.add_labels(frozenset({"flur"}))
    setup.adapter.save(entity)
    assert setup.registry.updates == [("sensor.temp", {"labels": {"klima", "flur"}, "device_id": "own1"})]
    pinned = {"device_pinned": True,
              "device_id": {"value": "own1", "original": "hue1"}}
    assert setup.source_file.entry(ENTITIES, "r1") == pinned
    entity = setup.adapter.load("r1")
    entity.reset_info(KEY.DEVICE_ID)
    setup.adapter.save(entity)
    assert setup.registry.entities["sensor.temp"].device_id == "hue1"
    assert setup.source_file.entry(ENTITIES, "r1") == {"device_pinned": True}


def test_given_up_entity_keeps_foreign_value_in_ha(setup: Setup) -> None:
    setup.conflict_guard.register(conflict_key("r1"))
    setup.conflict_guard.register(conflict_key("r1"))
    entity = setup.adapter.load("r1")
    entity.set_info(KEY.DEVICE_ID, "own1")
    setup.adapter.save(entity)
    assert setup.registry.updates == []
    assert setup.source_file.entry(ENTITIES, "r1") == {"device_id": {"value": "own1", "original": "hue1"}}


def test_ha_rejection_is_error_source(setup: Setup) -> None:
    setup.registry.reject = True
    entity = setup.adapter.load("r1")
    entity.remove_labels(frozenset({"klima"}))
    with pytest.raises(ErrorSource) as info:
        setup.adapter.save(entity)
    assert info.value.code == "ha_rejected"
    assert "sensor.temp" in info.value.message


def test_entity_category_settable_only_with_known_values(setup: Setup) -> None:
    setup.source_file.set_values(ENTITIES, "r2", {"entity_category": {"value": "diagnostic", "original": None}})
    entity = setup.adapter.load("r2")
    assert entity.can_set_info(KEY.ENTITY_CATEGORY)
    with pytest.raises(ErrorRule):
        entity.set_category("system")
    entity.accept_external_info(KEY.ENTITY_CATEGORY, setup.adapter.ha_info("r2", KEY.ENTITY_CATEGORY))
    assert entity.get(KEY.ENTITY_CATEGORY) == InfoOverridden("diagnostic", original="config")


def test_deleted_keep_and_discard(setup: Setup) -> None:
    setup.source_file.set_values(ENTITIES, "gone", {"device_pinned": True})
    entity = setup.adapter.load("gone")
    entity.mark_deleted(NOW)
    entity.mark_deleted(NOW + timedelta(days=1))
    assert entity.get(KEY.DELETED_AT) == NOW
    assert not entity.is_expired(NOW + timedelta(days=29))
    assert entity.is_expired(NOW + timedelta(days=30))
    entity.restore()
    assert entity.get(KEY.DELETED_AT) is None
    setup.adapter.discard(entity)
    assert setup.source_file.entry(ENTITIES, "gone") is None
