"""Lädt und speichert Geräte aus HAs DeviceRegistry und unserer Datei.
Quellen: HAs DeviceRegistry und Abschnitt ``devices`` in ``SourceFile``.
Ein Gerät gibt es, wenn es in HA oder in unserer Datei steht; fehlt es in
HA, ist ``exists`` ``False`` und die HA-Member sind leer. Für die Infos
ist der SaveLoadAdapter die Factory. Lehnt HA ab (``ValueError``),
wird daraus ``ErrorSource("ha_rejected")``.
"""

import logging
from collections.abc import Callable
from typing import Any, Final, override
from uuid import uuid4

from ...const import DOMAIN
from ...framework.conflict_guard import ConflictGuard
from ...framework.converter import CONVERTER_JSON_DATETIME_NULLABLE, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorSource
from ...framework.ha import ConfigEntries, DeviceEntry, DeviceRegistry, EnumDeviceEntryDisabler, EnumDeviceEntryType
from ...framework.item import EnumMemberSource, MemberKey
from ...framework.naming import checked_name
from ...framework.save_load_adapter import SaveLoadAdapterDeletable
from ...framework.source import EnumSourceFileSection, SourceFile
from ..info.converter_json_info import CONVERTER_JSON_INFO
from ..info.info import Info
from ..info.info_integration import InfoIntegration
from ..info.info_overridden import InfoOverridden
from ..info.info_own import InfoOwn
from .item_device import ItemDevice
from .item_device__member_key import DeviceMemberKey

_LOGGER: Final = logging.getLogger(__name__)

type _InfoValue = Callable[[DeviceEntry], str | None]


class SaveLoadAdapterDevice(SaveLoadAdapterDeletable[ItemDevice, DeviceEntry]):
    """Lädt und speichert Geräte aus HAs DeviceRegistry und unserer Datei."""

    # member
    # region
    _SECTION: Final = EnumSourceFileSection.DEVICES
    _HA_ARGUMENT: Final[dict[MemberKey[Any], str]] = {DeviceMemberKey.NAME: "name",
                                                      DeviceMemberKey.NAME_BY_USER: "name_by_user",
                                                      DeviceMemberKey.AREA_ID: "area_id",
                                                      DeviceMemberKey.VIA_DEVICE_ID: "via_device_id",
                                                      DeviceMemberKey.ENTRY_TYPE: "entry_type",
                                                      DeviceMemberKey.LABEL_IDS: "labels",
                                                      DeviceMemberKey.DISABLED_BY: "disabled_by"}
    """Änderbare HA-Member → Parameter von ``async_update_device``."""
    _INFO_VALUE: Final[dict[MemberKey[Info], _InfoValue]] = {
        DeviceMemberKey.MANUFACTURER: lambda entry: entry.manufacturer,
        DeviceMemberKey.MODEL: lambda entry: entry.model,
        DeviceMemberKey.MODEL_ID: lambda entry: entry.model_id,
        DeviceMemberKey.SW_VERSION: lambda entry: entry.sw_version,
        DeviceMemberKey.HW_VERSION: lambda entry: entry.hw_version,
        DeviceMemberKey.SERIAL_NUMBER: lambda entry: entry.serial_number,
        DeviceMemberKey.CONFIGURATION_URL: lambda entry: entry.configuration_url}
    """Wert jeder Info im HA-Eintrag."""
    # endregion

    # new
    # region
    def __init__(self, *,
                 device_registry: DeviceRegistry,
                 config_entries: ConfigEntries,
                 config_entry_id: str,
                 source_file: SourceFile,
                 conflict_guard: ConflictGuard) -> None:
        """``device_registry`` und ``source_file`` sind die Quellen; ``config_entries`` nennt die Integration eines
        Geräts. ``config_entry_id`` ist unser Integrationseintrag, an ihm hängen eigene Geräte. Was
        ``conflict_guard`` aufgegeben hat, wird nicht mehr nach HA geschrieben.
        """
        super().__init__(source_file=source_file, section=self._SECTION)
        self._device_registry: Final[DeviceRegistry] = device_registry
        self._config_entries: Final[ConfigEntries] = config_entries
        self._config_entry_id: Final[str] = config_entry_id
        self._conflict_guard: Final[ConflictGuard] = conflict_guard
    # endregion

    # methods
    # region
    def load_by_merged_into(self, target_id: str) -> list[ItemDevice]:
        """Alle Geräte, die in ``target_id`` zusammengefasst sind."""
        return self._load_where(DeviceMemberKey.MERGED_INTO_ID, target_id)

    def load_by_category(self, category_id: str) -> list[ItemDevice]:
        """Alle Geräte einer Kategorie."""
        return self._load_where(DeviceMemberKey.CATEGORY_ID, category_id)

    def load_by_sub_area(self, sub_area_id: str) -> list[ItemDevice]:
        """Alle Geräte eines Unterbereichs."""
        return self._load_where(DeviceMemberKey.SUB_AREA_ID, sub_area_id)

    def load_by_person(self, person_id: str) -> list[ItemDevice]:
        """Alle Geräte einer Person."""
        return self._load_where(DeviceMemberKey.PERSON_ID, person_id)

    def ha_info(self, device_id: str, key: MemberKey[Info]) -> str | None:
        """Aktueller Wert einer Info im HA-Eintrag; bei ``InfoOverridden`` steht im Item nur Soll und Original."""
        entry = self._device_registry.async_get(device_id)
        return None if entry is None else self._INFO_VALUE[key](entry)

    @override
    def apply_overridden(self, device: ItemDevice) -> bool:
        """Soll gegen Ist (E20): jede überschriebene Info, die in HA abweicht, nach HA schreiben.
        Nötig, wenn eine Integration Werte gesetzt haben kann; sonst schreibt ``save()`` nur Geändertes.
        ``True``, wenn etwas geschrieben wurde. Aufgegebene Geräte (E35) bleiben, wie sie sind.
        """
        entry = self._device_registry.async_get(device.id)
        if entry is None or self._conflict_guard.is_given_up(conflict_key(device.id)): return False
        ha_values: dict[str, Any] = {}
        for key in DeviceMemberKey.INFOS:
            info = device.get(key)
            if isinstance(info, InfoOverridden) and self._INFO_VALUE[key](entry) != info.value:
                ha_values[key.name] = info.value
        if not ha_values: return False
        _LOGGER.debug("Soll gegen Ist Gerät %s: %s", device.id, ha_values)
        try:
            self._device_registry.async_update_device(device.id, **ha_values)
        except ValueError as err:
            raise _ha_rejected(device.display_name, err) from err
        return True

    def create_own(self, *, name: str, manufacturer: str | None, model: str | None) -> ItemDevice:
        """Eigenes Gerät in HA an unserem Integrationseintrag; Name nach ``checked_name()``."""
        name = checked_name(name)
        try:
            entry = self._device_registry.async_get_or_create(config_entry_id=self._config_entry_id,
                                                              identifiers={(DOMAIN, uuid4().hex)},
                                                              manufacturer=manufacturer,
                                                              model=model,
                                                              name=name)
        except ValueError as err:
            raise _ha_rejected(name, err) from err
        return self._from_sources(entry.id, entry, None)

    def remove(self, device: ItemDevice) -> None:
        """Gerät in HA löschen, ohne Prüfung, ob es ein eigenes ist."""
        self._device_registry.async_remove_device(device.id)

    @override
    def _ha_entry(self, id: str) -> DeviceEntry | None:
        return self._device_registry.async_get(id)

    @override
    def _ha_entries(self) -> dict[str, DeviceEntry]:
        return {entry.id: entry for entry in self._device_registry.devices}

    @override
    def _write(self, item: ItemDevice) -> None:
        """Erst HA, dann unsere Datei (E7); in HA nur, wenn es das Gerät dort gibt."""
        ha_values: dict[str, Any] = {self._HA_ARGUMENT[key]: _ha_value(value)
                                     for key, value in item.changes(EnumMemberSource.HA).items()}
        file_values = item.changes_json(EnumMemberSource.DM)
        file_removed: list[str] = []
        given_up = self._conflict_guard.is_given_up(conflict_key(item.id))
        info_changes = item.changes(EnumMemberSource.INFO)
        for key in DeviceMemberKey.INFOS:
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
                self._device_registry.async_update_device(item.id, **ha_values)
            except ValueError as err:
                raise _ha_rejected(item.display_name, err) from err
        if file_values:
            self._source_file.set_values(self._SECTION, item.id, file_values)
        if file_removed:
            self._source_file.remove_values(self._SECTION, item.id, file_removed)

    def _load_where(self, key: MemberKey[str | None], id: str) -> list[ItemDevice]:
        """Geräte, deren Verweis in unserer Datei auf ``id`` zeigt."""
        return self.load_many([device_id for device_id, data in self._source_file.section(self._SECTION).items()
                               if data.get(key.name) == id])

    @override
    def _from_sources(self, id: str, entry: DeviceEntry | None, data: dict[str, JsonValueType] | None) -> ItemDevice:
        """``ItemDevice`` aus HA-Eintrag und unserem Eintrag (beide dürfen fehlen, nicht zugleich)."""
        data = data or {}
        integration_id = None if entry is None else self._integration_of(entry)
        infos = {key: self._info(entry, data, key, is_own=integration_id == DOMAIN) for key in DeviceMemberKey.INFOS}
        deleted_at = CONVERTER_JSON_DATETIME_NULLABLE.from_json(data.get(DeviceMemberKey.DELETED_AT.name))
        return ItemDevice(id=id,
                          exists=entry is not None,
                          name="" if entry is None else entry.name or "",
                          name_by_user=None if entry is None else entry.name_by_user,
                          area_id=None if entry is None else entry.area_id,
                          via_device_id=None if entry is None else entry.via_device_id,
                          entry_type=_entry_type(entry),
                          label_ids=frozenset() if entry is None else frozenset(entry.labels),
                          disabled_by=_disabled_by(entry),
                          integration_id=integration_id,
                          category_id=_str_nullable(data, DeviceMemberKey.CATEGORY_ID),
                          merged_into_id=_str_nullable(data, DeviceMemberKey.MERGED_INTO_ID),
                          person_id=_str_nullable(data, DeviceMemberKey.PERSON_ID),
                          sub_area_id=_str_nullable(data, DeviceMemberKey.SUB_AREA_ID),
                          deleted_at=deleted_at,
                          description=_str_nullable(data, DeviceMemberKey.DESCRIPTION),
                          manufacturer=infos[DeviceMemberKey.MANUFACTURER],
                          model=infos[DeviceMemberKey.MODEL],
                          model_id=infos[DeviceMemberKey.MODEL_ID],
                          sw_version=infos[DeviceMemberKey.SW_VERSION],
                          hw_version=infos[DeviceMemberKey.HW_VERSION],
                          serial_number=infos[DeviceMemberKey.SERIAL_NUMBER],
                          configuration_url=infos[DeviceMemberKey.CONFIGURATION_URL])

    def _integration_of(self, entry: DeviceEntry) -> str | None:
        """Name der Haupt-Integration (``domain`` ihres Integrationseintrags).
        Am Gerät steht nur die ID dieses Eintrags, den Namen kennt erst ``ConfigEntries``.
        """
        if entry.config_entry_id is None: return None
        config_entry = self._config_entries.async_get_entry(entry.config_entry_id)
        return None if config_entry is None else config_entry.domain

    def _info(self,
              entry: DeviceEntry | None,
              data: dict[str, JsonValueType],
              key: MemberKey[Info],
              *,
              is_own: bool) -> Info:
        """Factory: eigenes Gerät → ``InfoOwn``, Sollwert in der Datei → ``InfoOverridden``, sonst Integration.
        Eigene Geräte haben nie einen Sollwert in der Datei.
        """
        value = None if entry is None else self._INFO_VALUE[key](entry)
        if is_own: return InfoOwn(value)
        if key.name in data: return CONVERTER_JSON_INFO.from_json(data[key.name])
        return InfoIntegration(value)
    # endregion


def conflict_key(device_id: str) -> str:
    """Schlüssel des Geräts im ``ConflictGuard``."""
    return f"device:{device_id}"


def _disabled_by(entry: DeviceEntry | None) -> EnumDeviceEntryDisabler | None:
    """HA liefert sein eigenes ``DeviceEntryDisabler``; wir übernehmen den Wert in unser Enum.
    Unbekannter Wert (neue HA-Version) → ``UNKNOWN`` und Warnung, damit das Laden nicht scheitert.
    """
    if entry is None or entry.disabled_by is None: return None
    try:
        return EnumDeviceEntryDisabler(entry.disabled_by)
    except ValueError:
        _LOGGER.warning("Gerät %s: unbekannter disabled_by-Wert %r, EnumDeviceEntryDisabler prüfen",
                        entry.id,
                        entry.disabled_by)
        return EnumDeviceEntryDisabler.UNKNOWN


def _entry_type(entry: DeviceEntry | None) -> EnumDeviceEntryType | None:
    """HAs ``DeviceEntryType`` in unserem Enum; unbekannter Wert → ``UNKNOWN`` und Warnung."""
    if entry is None or entry.entry_type is None: return None
    try:
        return EnumDeviceEntryType(entry.entry_type)
    except ValueError:
        _LOGGER.warning("Gerät %s: unbekannter entry_type-Wert %r, EnumDeviceEntryType prüfen",
                        entry.id,
                        entry.entry_type)
        return EnumDeviceEntryType.UNKNOWN


def _str_nullable(data: dict[str, JsonValueType], key: MemberKey[str | None]) -> str | None:
    return CONVERTER_JSON_STR_NULLABLE.from_json(data.get(key.name))


def _ha_value(value: object) -> object:
    """Labels übergibt HA als ``set``."""
    return set(value) if isinstance(value, frozenset) else value


def _ha_rejected(name: str, err: ValueError) -> ErrorSource:
    """``name`` nennt in der Meldung das Gerät."""
    return ErrorSource(code="ha_rejected", message=f"HA lehnt das Gerät „{name}“ ab: {err}")
