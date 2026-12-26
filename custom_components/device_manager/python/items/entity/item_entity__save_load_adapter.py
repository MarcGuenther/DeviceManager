"""Lädt und speichert Entitäten aus HAs EntityRegistry und unserer Datei.
Quellen: HAs EntityRegistry und Abschnitt ``entities`` in ``SourceFile``.
``id`` ist die Registry-ID; Panel und HA-Events nennen die sichtbare
``entity_id``, die übersetzt ``load_by_entity_ids``. Eine Entität gibt
es, wenn sie in HA oder in unserer Datei steht; fehlt sie in HA, ist
``exists`` ``False`` und die HA-Member sind leer. Lehnt HA ab
(``ValueError``), wird daraus ``ErrorSource("ha_rejected")``.
"""

import logging
from collections.abc import Callable
from typing import Any, Final, override

from ...framework.conflict_guard import ConflictGuard
from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_DATETIME_NULLABLE, JsonValueType
from ...framework.error import ErrorNotFound, ErrorSource
from ...framework.ha import EntityEntry, EntityRegistry, EnumRegistryEntryDisabler
from ...framework.item import EnumMemberSource, MemberKey
from ...framework.save_load_adapter import SaveLoadAdapterDeletable
from ...framework.source import EnumSourceFileSection, SourceFile
from ..info.converter_json_info import CONVERTER_JSON_INFO
from ..info.info import Info
from ..info.info_integration import InfoIntegration
from ..info.info_overridden import InfoOverridden
from .item_entity import ItemEntity
from .item_entity__member_key import EntityMemberKey

_LOGGER: Final = logging.getLogger(__name__)

type _InfoValue = Callable[[EntityEntry], str | None]


class SaveLoadAdapterEntity(SaveLoadAdapterDeletable[ItemEntity, EntityEntry]):
    """Lädt und speichert Entitäten aus HAs EntityRegistry und unserer Datei."""

    # member
    # region
    _SECTION: Final = EnumSourceFileSection.ENTITIES
    _INFO_VALUE: Final[dict[MemberKey[Info], _InfoValue]] = {
        EntityMemberKey.DEVICE_ID: lambda entry: entry.device_id,
        EntityMemberKey.ENTITY_CATEGORY: lambda entry: entry.entity_category}
    """Wert jeder Info im HA-Eintrag."""
    # endregion

    # new
    # region
    def __init__(self, *,
                 entity_registry: EntityRegistry,
                 source_file: SourceFile,
                 conflict_guard: ConflictGuard) -> None:
        """``entity_registry`` und ``source_file`` sind die Quellen. Was ``conflict_guard`` aufgegeben hat,
        wird nicht mehr nach HA geschrieben.
        """
        super().__init__(source_file=source_file, section=self._SECTION)
        self._entity_registry: Final[EntityRegistry] = entity_registry
        self._conflict_guard: Final[ConflictGuard] = conflict_guard
    # endregion

    # methods
    # region
    def load_by_entity_ids(self, entity_ids: list[str]) -> list[ItemEntity]:
        """Entitäten zu sichtbaren IDs; nur solche, die es in HA gibt (sonst ``ErrorNotFound``)."""
        ids: list[str] = []
        for entity_id in entity_ids:
            entry = self._entity_registry.entities.get(entity_id)
            if entry is None:
                raise ErrorNotFound(code="not_found", message=f"Entität {entity_id} gibt es nicht")
            ids.append(entry.id)
        return self.load_many(ids)

    def load_by_device(self, device_id: str) -> list[ItemEntity]:
        """Alle Entitäten, die in HA gerade an ``device_id`` hängen."""
        return self.load_many([entry.id for entry in self._entity_registry.entities.values()
                               if entry.device_id == device_id])

    def ha_info(self, id: str, key: MemberKey[Info]) -> str | None:
        """Aktueller Wert einer Info im HA-Eintrag; bei ``InfoOverridden`` steht im Item nur Soll und Original."""
        entry = self._ha_entry(id)
        return None if entry is None else self._INFO_VALUE[key](entry)

    @override
    def apply_overridden(self, entity: ItemEntity) -> bool:
        """Soll gegen Ist (E20): jede überschriebene Info, die in HA abweicht, nach HA schreiben.
        Nötig, wenn eine Integration Werte gesetzt haben kann; sonst schreibt ``save()`` nur Geändertes.
        ``True``, wenn etwas geschrieben wurde. Aufgegebene Entitäten (E35) bleiben, wie sie sind.
        """
        entry = self._ha_entry(entity.id)
        if entry is None or self._conflict_guard.is_given_up(conflict_key(entity.id)): return False
        ha_values: dict[str, Any] = {}
        for key in EntityMemberKey.INFOS:
            info = entity.get(key)
            if isinstance(info, InfoOverridden) and self._INFO_VALUE[key](entry) != info.value:
                ha_values[key.name] = info.value
        if not ha_values: return False
        _LOGGER.debug("Soll gegen Ist Entität %s: %s", entry.entity_id, ha_values)
        try:
            self._entity_registry.async_update_entity(entry.entity_id, **ha_values)
        except ValueError as err:
            raise _ha_rejected(entry.entity_id, err) from err
        return True

    @override
    def _write(self, item: ItemEntity) -> None:
        """Erst HA, dann unsere Datei (E7); in HA nur, wenn es die Entität dort gibt."""
        ha_values: dict[str, Any] = {}
        if EntityMemberKey.LABEL_IDS in item.changes(EnumMemberSource.HA):
            ha_values["labels"] = set(item.get(EntityMemberKey.LABEL_IDS))
        file_values = item.changes_json(EnumMemberSource.DM)
        file_removed: list[str] = []
        given_up = self._conflict_guard.is_given_up(conflict_key(item.id))
        info_changes = item.changes(EnumMemberSource.INFO)
        for key in EntityMemberKey.INFOS:
            if key not in info_changes:
                continue
            info = item.get(key)
            if not given_up:
                ha_values[key.name] = info.value
            if isinstance(info, InfoOverridden):
                file_values[key.name] = CONVERTER_JSON_INFO.to_json(info)
            else:
                file_removed.append(key.name)
        if ha_values and item.exists:
            try:
                self._entity_registry.async_update_entity(item.get(EntityMemberKey.ENTITY_ID), **ha_values)
            except ValueError as err:
                raise _ha_rejected(item.get(EntityMemberKey.ENTITY_ID), err) from err
        if file_values:
            self._source_file.set_values(self._SECTION, item.id, file_values)
        if file_removed:
            self._source_file.remove_values(self._SECTION, item.id, file_removed)

    @override
    def _ha_entry(self, id: str) -> EntityEntry | None:
        """HA-Eintrag zur Registry-ID; ``async_get`` nimmt auch sichtbare IDs, die zählen hier nicht."""
        entry = self._entity_registry.async_get(id)
        return entry if entry is not None and entry.id == id else None

    @override
    def _ha_entries(self) -> dict[str, EntityEntry]:
        return {entry.id: entry for entry in self._entity_registry.entities.values()}

    @override
    def _from_sources(self, id: str, entry: EntityEntry | None, data: dict[str, JsonValueType] | None) -> ItemEntity:
        """``ItemEntity`` aus HA-Eintrag und unserem Eintrag (beide dürfen fehlen, nicht zugleich)."""
        data = data or {}
        infos = {key: self._info(entry, data, key) for key in EntityMemberKey.INFOS}
        device_pinned = CONVERTER_JSON_BOOL.from_json(data.get(EntityMemberKey.DEVICE_PINNED.name, False))
        deleted_at = CONVERTER_JSON_DATETIME_NULLABLE.from_json(data.get(EntityMemberKey.DELETED_AT.name))
        return ItemEntity(id=id,
                          exists=entry is not None,
                          entity_id="" if entry is None else entry.entity_id,
                          name=None if entry is None else entry.name,
                          original_name=None if entry is None else entry.original_name,
                          icon=None if entry is None else entry.icon,
                          original_icon=None if entry is None else entry.original_icon,
                          label_ids=frozenset() if entry is None else frozenset(entry.labels),
                          disabled_by=_disabled_by(entry),
                          hidden_by=None if entry is None else entry.hidden_by,
                          device_pinned=device_pinned,
                          deleted_at=deleted_at,
                          device_id=infos[EntityMemberKey.DEVICE_ID],
                          entity_category=infos[EntityMemberKey.ENTITY_CATEGORY])

    def _info(self, entry: EntityEntry | None, data: dict[str, JsonValueType], key: MemberKey[Info]) -> Info:
        """Factory: Sollwert in der Datei → ``InfoOverridden``, sonst Wert der Integration."""
        if key.name in data: return CONVERTER_JSON_INFO.from_json(data[key.name])
        return InfoIntegration(None if entry is None else self._INFO_VALUE[key](entry))
    # endregion


def conflict_key(entity_id: str) -> str:
    """Schlüssel der Entität im ``ConflictGuard``; ``entity_id`` ist die Registry-ID."""
    return f"entity:{entity_id}"


def _disabled_by(entry: EntityEntry | None) -> EnumRegistryEntryDisabler | None:
    """HA liefert sein eigenes ``RegistryEntryDisabler``; wir übernehmen den Wert in unser Enum.
    Unbekannter Wert (neue HA-Version) → ``UNKNOWN`` und Warnung, damit das Laden nicht scheitert.
    """
    if entry is None or entry.disabled_by is None: return None
    try:
        return EnumRegistryEntryDisabler(entry.disabled_by)
    except ValueError:
        _LOGGER.warning("Entität %s: unbekannter disabled_by-Wert %r, EnumRegistryEntryDisabler prüfen",
                        entry.entity_id,
                        entry.disabled_by)
        return EnumRegistryEntryDisabler.UNKNOWN


def _ha_rejected(entity_id: str, err: ValueError) -> ErrorSource:
    """``entity_id`` nennt in der Meldung die Entität; Namen wie „Temperatur“ haben oft mehrere."""
    return ErrorSource(code="ha_rejected", message=f"HA lehnt die Entität {entity_id} ab: {err}")
