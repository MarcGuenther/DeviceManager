"""Lädt und speichert Geräte aus HAs DeviceRegistry und unserer Datei (Class Scheme.md, 2.1, 3.2)."""

import logging
from collections.abc import Callable
from typing import Any, Final, override
from uuid import uuid4

from ...const import DOMAIN
from ...framework.conflict_guard import ConflictGuard
from ...framework.converter import CONVERTER_JSON_DATETIME_NULLABLE, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorNotFound, ErrorSource
from ...framework.ha import ConfigEntries, DeviceEntry, DeviceRegistry, EnumDeviceEntryDisabler
from ...framework.item import EnumMemberSource, MemberKey
from ...framework.naming import checked_name
from ...framework.save_load_adapter import SaveLoadAdapter
from ...framework.source import EnumSourceFileSection, SourceFile
from ..info.converter_json_info import CONVERTER_JSON_INFO
from ..info.info import Info
from ..info.info_integration import InfoIntegration
from ..info.info_overridden import InfoOverridden
from ..info.info_own import InfoOwn
from .item_device import ItemDevice
from .item_device__member_key import DeviceMemberKey

_LOGGER: Final = logging.getLogger(__name__)
_SECTION: Final = EnumSourceFileSection.DEVICES
_KEY: Final = DeviceMemberKey

_HA_ARGUMENT: Final[dict[MemberKey[Any], str]] = {_KEY.NAME: "name",
                                                  _KEY.NAME_BY_USER: "name_by_user",
                                                  _KEY.AREA_ID: "area_id",
                                                  _KEY.LABEL_IDS: "labels",
                                                  _KEY.DISABLED_BY: "disabled_by"}
"""Änderbare HA-Member → Parameter von ``async_update_device``."""

type _InfoValue = Callable[[DeviceEntry], str | None]

_INFO_VALUE: Final[dict[MemberKey[Info], _InfoValue]] = {_KEY.MANUFACTURER: lambda entry: entry.manufacturer,
                                                         _KEY.MODEL: lambda entry: entry.model,
                                                         _KEY.MODEL_ID: lambda entry: entry.model_id,
                                                         _KEY.SW_VERSION: lambda entry: entry.sw_version,
                                                         _KEY.HW_VERSION: lambda entry: entry.hw_version,
                                                         _KEY.SERIAL_NUMBER: lambda entry: entry.serial_number}
"""Wert jeder Info im HA-Eintrag."""


class SaveLoadAdapterDevice(SaveLoadAdapter[ItemDevice]):
    """Quellen: HAs DeviceRegistry und Abschnitt ``devices`` in ``SourceFile``.

    Ein Gerät gibt es, wenn es in HA oder in unserer Datei steht; fehlt es in
    HA, ist ``exists`` ``False`` und die HA-Member sind leer. Für die Infos
    ist der SaveLoadAdapter die Factory (3.5). Lehnt HA ab (``ValueError``),
    wird daraus ``ErrorSource("ha_rejected")`` (1.10).
    """

    def __init__(self, *,
                 device_registry: DeviceRegistry,
                 config_entries: ConfigEntries,
                 config_entry_id: str,
                 source_file: SourceFile,
                 conflict_guard: ConflictGuard) -> None:
        self._device_registry: Final[DeviceRegistry] = device_registry
        self._config_entries: Final[ConfigEntries] = config_entries
        self._config_entry_id: Final[str] = config_entry_id
        self._source_file: Final[SourceFile] = source_file
        self._conflict_guard: Final[ConflictGuard] = conflict_guard

    @override
    def exists(self, id: str) -> bool:
        return (self._device_registry.async_get(id) is not None
                or self._source_file.entry(_SECTION, id) is not None)

    def load_by_merged_into(self, target_id: str) -> list[ItemDevice]:
        """Alle Geräte, die in ``target_id`` zusammengefasst sind."""
        return self._load_where(_KEY.MERGED_INTO_ID,
                                target_id)

    def load_by_category(self, category_id: str) -> list[ItemDevice]:
        """Alle Geräte einer Kategorie."""
        return self._load_where(_KEY.CATEGORY_ID,
                                category_id)

    def load_by_sub_area(self, sub_area_id: str) -> list[ItemDevice]:
        """Alle Geräte eines Unterbereichs."""
        return self._load_where(_KEY.SUB_AREA_ID,
                                sub_area_id)

    def load_by_person(self, person_id: str) -> list[ItemDevice]:
        """Alle Geräte einer Person."""
        return self._load_where(_KEY.PERSON_ID,
                                person_id)

    def ha_info(self,
                device_id: str,
                key: MemberKey[Info]) -> str | None:
        """Aktueller Wert einer Info im HA-Eintrag; bei ``InfoOverridden`` steht im Item nur Soll und Original."""
        entry = self._device_registry.async_get(device_id)
        return None if entry is None else _INFO_VALUE[key](entry)

    def apply_overridden(self, device: ItemDevice) -> bool:
        """Soll gegen Ist (3.14.3): jede überschriebene Info, die in HA abweicht, nach HA schreiben.

        Für die Stellen, an denen eine Integration Werte gesetzt haben kann
        (Start, ``create``, ``update``); sonst schreibt ``save()`` nur
        Geändertes. Liefert, ob etwas geschrieben wurde. Aufgegebene Geräte (3.14.2) bleiben, wie sie sind.
        """
        entry = self._device_registry.async_get(device.id)
        if entry is None or self._conflict_guard.is_given_up(conflict_key(device.id)):
            return False
        ha_values: dict[str, Any] = {key.name: info.value
                                     for key in _KEY.INFOS
                                     if isinstance(info := device.get(key), InfoOverridden)
                                     and _INFO_VALUE[key](entry) != info.value}
        if not ha_values:
            return False
        _LOGGER.debug("Soll gegen Ist Gerät %s: %s",
                      device.id,
                      ha_values)
        try:
            self._device_registry.async_update_device(device.id,
                                                      **ha_values)
        except ValueError as err:
            raise _ha_rejected(err) from err
        return True

    def create_own(self, *,
                   name: str,
                   manufacturer: str | None,
                   model: str | None) -> ItemDevice:
        """Eigenes Gerät in HA an unserem Integrationseintrag; Name nach ``checked_name()``."""
        name = checked_name(name)
        try:
            entry = self._device_registry.async_get_or_create(config_entry_id=self._config_entry_id,
                                                              identifiers={(DOMAIN, uuid4().hex)},
                                                              manufacturer=manufacturer,
                                                              model=model,
                                                              name=name)
        except ValueError as err:
            raise _ha_rejected(err) from err
        return self._from_sources(entry.id,
                                  entry,
                                  None)

    def remove(self, device: ItemDevice) -> None:
        """Gerät in HA löschen; nur eigene Geräte, das prüft ``ServiceDevice``."""
        self._device_registry.async_remove_device(device.id)

    def purge(self, device: ItemDevice) -> None:
        """Unseren Eintrag endgültig entfernen."""
        self._source_file.remove_entry(_SECTION,
                                       device.id)

    @override
    def _read(self, id: str) -> ItemDevice:
        entry = self._device_registry.async_get(id)
        data = self._source_file.entry(_SECTION, id)
        if entry is None and data is None:
            raise ErrorNotFound(code="not_found",
                                message=f"Gerät {id} gibt es nicht")
        return self._from_sources(id,
                                  entry,
                                  data)

    @override
    def _read_all(self) -> list[ItemDevice]:
        """Alle Geräte aus HA, dazu die nur in unserer Datei (in HA gelöscht)."""
        section = self._source_file.section(_SECTION)
        devices = [self._from_sources(entry.id, entry, section.get(entry.id))
                   for entry in self._device_registry.devices]
        in_ha = {device.id for device in devices}
        devices += [self._from_sources(id, None, data)
                    for id, data in section.items() if id not in in_ha]
        return devices

    @override
    def _write(self, item: ItemDevice) -> None:
        """Erst HA, dann unsere Datei (1.9); in HA nur, wenn es das Gerät dort gibt."""
        ha_values: dict[str, Any] = {_HA_ARGUMENT[key]: _ha_value(value)
                                     for key, value in item.changes(EnumMemberSource.HA).items()}
        file_values = item.changes_json(EnumMemberSource.DM)
        file_removed: list[str] = []
        given_up = self._conflict_guard.is_given_up(conflict_key(item.id))
        info_changes = item.changes(EnumMemberSource.INFO)
        for key in _KEY.INFOS:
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
                self._device_registry.async_update_device(item.id,
                                                          **ha_values)
            except ValueError as err:
                raise _ha_rejected(err) from err
        if file_values:
            self._source_file.set_values(_SECTION,
                                         item.id,
                                         file_values)
        if file_removed:
            self._source_file.remove_values(_SECTION,
                                            item.id,
                                            file_removed)

    def _load_where(self,
                    key: MemberKey[str | None],
                    id: str) -> list[ItemDevice]:
        """Geräte, deren Verweis in unserer Datei auf ``id`` zeigt."""
        return self.load_many([device_id
                               for device_id, data in self._source_file.section(_SECTION).items()
                               if data.get(key.name) == id])

    def _from_sources(self,
                      id: str,
                      entry: DeviceEntry | None,
                      data: dict[str, JsonValueType] | None) -> ItemDevice:
        """``ItemDevice`` aus HA-Eintrag und unserem Eintrag (beide dürfen fehlen, nicht zugleich)."""
        data = data or {}
        integration_id = None if entry is None else self._integration_of(entry)
        infos = {key: _info(entry,
                            data,
                            key,
                            is_own=integration_id == DOMAIN)
                 for key in _KEY.INFOS}
        return ItemDevice(id=id,
                          exists=entry is not None,
                          name="" if entry is None else entry.name or "",
                          name_by_user=None if entry is None else entry.name_by_user,
                          area_id=None if entry is None else entry.area_id,
                          via_device_id=None if entry is None else entry.via_device_id,
                          configuration_url=None if entry is None else entry.configuration_url,
                          label_ids=frozenset() if entry is None else frozenset(entry.labels),
                          disabled_by=_disabled_by(entry),
                          integration_id=integration_id,
                          category_id=_str_nullable(data, _KEY.CATEGORY_ID),
                          merged_into_id=_str_nullable(data, _KEY.MERGED_INTO_ID),
                          person_id=_str_nullable(data, _KEY.PERSON_ID),
                          sub_area_id=_str_nullable(data, _KEY.SUB_AREA_ID),
                          deleted_at=CONVERTER_JSON_DATETIME_NULLABLE.from_json(data.get(_KEY.DELETED_AT.name)),
                          description=_str_nullable(data, _KEY.DESCRIPTION),
                          manufacturer=infos[_KEY.MANUFACTURER],
                          model=infos[_KEY.MODEL],
                          model_id=infos[_KEY.MODEL_ID],
                          sw_version=infos[_KEY.SW_VERSION],
                          hw_version=infos[_KEY.HW_VERSION],
                          serial_number=infos[_KEY.SERIAL_NUMBER])

    def _integration_of(self, entry: DeviceEntry) -> str | None:
        """Name der Haupt-Integration (``domain`` ihres Integrationseintrags)."""
        if entry.config_entry_id is None:
            return None
        config_entry = self._config_entries.async_get_entry(entry.config_entry_id)
        return None if config_entry is None else config_entry.domain


def conflict_key(device_id: str) -> str:
    """Schlüssel des Geräts im ``ConflictGuard`` (3.14.2)."""
    return f"device:{device_id}"


def _info(entry: DeviceEntry | None,
          data: dict[str, JsonValueType],
          key: MemberKey[Info],
          *,
          is_own: bool) -> Info:
    """Factory (3.5): eigenes Gerät → ``InfoOwn``, Sollwert in der Datei → ``InfoOverridden``, sonst Integration.

    Eigene Geräte haben nie einen Sollwert in der Datei.
    """
    value = None if entry is None else _INFO_VALUE[key](entry)
    if is_own:
        return InfoOwn(value)
    if key.name in data:
        return CONVERTER_JSON_INFO.from_json(data[key.name])
    return InfoIntegration(value)


def _disabled_by(entry: DeviceEntry | None) -> EnumDeviceEntryDisabler | None:
    """HA liefert sein eigenes ``DeviceEntryDisabler``; wir übernehmen den Wert in unser Enum.
    Unbekannter Wert (neue HA-Version) → ``UNKNOWN`` und Warnung, damit das Laden nicht scheitert.
    """
    if entry is None or entry.disabled_by is None:
        return None
    try:
        return EnumDeviceEntryDisabler(entry.disabled_by)
    except ValueError:
        _LOGGER.warning("Gerät %s: unbekannter disabled_by-Wert %r, EnumDeviceEntryDisabler prüfen",
                        entry.id,
                        entry.disabled_by)
        return EnumDeviceEntryDisabler.UNKNOWN


def _str_nullable(data: dict[str, JsonValueType],
                  key: MemberKey[str | None]) -> str | None:
    return CONVERTER_JSON_STR_NULLABLE.from_json(data.get(key.name))


def _ha_value(value: object) -> object:
    """Labels übergibt HA als ``set``."""
    return set(value) if isinstance(value, frozenset) else value


def _ha_rejected(err: ValueError) -> ErrorSource:
    return ErrorSource(code="ha_rejected",
                       message=f"HA lehnt das Gerät ab: {err}")
