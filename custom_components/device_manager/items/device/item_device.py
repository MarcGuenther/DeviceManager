"""Ein Gerät aus HA mit den Daten des Device Managers (Class Scheme.md, 2.1)."""

from datetime import datetime, timedelta
from typing import Final

from ...const import DOMAIN
from ...framework.converter import CONVERTER_JSON_DATETIME_NULLABLE, CONVERTER_JSON_STR_NULLABLE
from ...framework.error import ErrorRule
from ...framework.item import Item, Member, MemberKey
from ...framework.naming import checked_name
from ..info.converter_json_info import CONVERTER_JSON_INFO
from ..info.info import Info
from ..info.info_overridden import InfoOverridden
from .item_device__member_key import DeviceMemberKey

DELETED_KEEP_DAYS: Final = 30
DISABLED_BY_USER: Final = "user"
DISABLED_BY_CONFIG_ENTRY: Final = "config_entry"

_KEY: Final = DeviceMemberKey


class ItemDevice(Item):
    """``id`` ist die Geräte-ID von HA; baut nur ``SaveLoadAdapterDevice``.

    Fehlt das Gerät in HA (``exists`` ist ``False``), sind die HA-Member leer.
    """

    def __init__(self, *,
                 id: str,
                 exists: bool,
                 name: str,
                 name_by_user: str | None,
                 area_id: str | None,
                 via_device_id: str | None,
                 configuration_url: str | None,
                 label_ids: frozenset[str],
                 disabled_by: str | None,
                 integration_id: str | None,
                 category_id: str | None,
                 merged_into_id: str | None,
                 person_id: str | None,
                 sub_area_id: str | None,
                 deleted_at: datetime | None,
                 description: str | None,
                 manufacturer: Info,
                 model: Info,
                 model_id: Info,
                 sw_version: Info,
                 hw_version: Info,
                 serial_number: Info) -> None:
        super().__init__(id=id)
        self._exists: Final = exists
        self._add_member(_KEY.NAME,
                         name)
        self._add_member(_KEY.NAME_BY_USER,
                         name_by_user)
        self._add_member(_KEY.AREA_ID,
                         area_id)
        self._add_member(_KEY.VIA_DEVICE_ID,
                         via_device_id)
        self._add_member(_KEY.CONFIGURATION_URL,
                         configuration_url)
        self._add_member(_KEY.LABEL_IDS,
                         label_ids)
        self._add_member(_KEY.DISABLED_BY,
                         disabled_by)
        self._add_member(_KEY.INTEGRATION_ID,
                         integration_id)
        self._add_member(_KEY.CATEGORY_ID,
                         category_id,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.MERGED_INTO_ID,
                         merged_into_id,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.PERSON_ID,
                         person_id,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.SUB_AREA_ID,
                         sub_area_id,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.DELETED_AT,
                         deleted_at,
                         CONVERTER_JSON_DATETIME_NULLABLE)
        self._add_member(_KEY.DESCRIPTION,
                         description,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.MANUFACTURER,
                         manufacturer,
                         CONVERTER_JSON_INFO)
        self._add_member(_KEY.MODEL,
                         model,
                         CONVERTER_JSON_INFO)
        self._add_member(_KEY.MODEL_ID,
                         model_id,
                         CONVERTER_JSON_INFO)
        self._add_member(_KEY.SW_VERSION,
                         sw_version,
                         CONVERTER_JSON_INFO)
        self._add_member(_KEY.HW_VERSION,
                         hw_version,
                         CONVERTER_JSON_INFO)
        self._add_member(_KEY.SERIAL_NUMBER,
                         serial_number,
                         CONVERTER_JSON_INFO)

    # Allgemein

    @property
    def effective_area(self) -> str | None:
        """Unterbereich, falls gesetzt, sonst HA-Bereich (so zeigt es das Panel)."""
        sub_area_id = self.get(_KEY.SUB_AREA_ID)
        if sub_area_id is not None:
            return sub_area_id
        return self.get(_KEY.AREA_ID)

    # Home Assistant

    @property
    def display_name(self) -> str:
        """``name_by_user``, sonst ``name``."""
        name_by_user = self.get(_KEY.NAME_BY_USER)
        if name_by_user is not None:
            return name_by_user
        return self.get(_KEY.NAME)

    @property
    def disabled(self) -> bool:
        """In HA deaktiviert."""
        return self.get(_KEY.DISABLED_BY) is not None

    @property
    def exists(self) -> bool:
        """Gibt es das Gerät gerade in HA?"""
        return self._exists

    @property
    def is_own(self) -> bool:
        """Vom Device Manager selbst angelegt."""
        return self.get(_KEY.INTEGRATION_ID) == DOMAIN

    @property
    def can_delete(self) -> bool:
        """Nur eigene Geräte dürfen gelöscht werden."""
        return self.is_own

    @property
    def can_enable(self) -> bool:
        """Nicht, solange der Integrationseintrag deaktiviert ist."""
        return self.get(_KEY.DISABLED_BY) != DISABLED_BY_CONFIG_ENTRY

    def rename(self, name: str) -> None:
        """Neuer Name nach ``checked_name()``: bei eigenen Geräten ``name``, sonst ``name_by_user``."""
        checked = checked_name(name)
        if self.is_own:
            self._member(_KEY.NAME).set(checked)
        else:
            self._member(_KEY.NAME_BY_USER).set(checked)

    def reset_name(self) -> None:
        """Vom Nutzer vergebenen Namen löschen; angezeigt wird wieder ``name``."""
        self._member(_KEY.NAME_BY_USER).set(None)

    def add_labels(self, label_ids: frozenset[str]) -> None:
        """Labels ergänzen; den Schutz gepflegter Labels übernimmt ``ServiceDevice``."""
        member = self._member(_KEY.LABEL_IDS)
        member.set(member.value | label_ids)

    def remove_labels(self, label_ids: frozenset[str]) -> None:
        """Labels entfernen; den Schutz gepflegter Labels übernimmt ``ServiceDevice``."""
        member = self._member(_KEY.LABEL_IDS)
        member.set(member.value - label_ids)

    def enable(self) -> None:
        """Aktivieren; nur wenn ``can_enable``, sonst ``ErrorRule``."""
        if not self.can_enable:
            raise ErrorRule(code="enable_blocked",
                            message=f"Gerät {self.id}: erst die Integration in HA aktivieren")
        self._member(_KEY.DISABLED_BY).set(None)

    def disable(self) -> None:
        """Durch den Nutzer deaktivieren; ist das Gerät schon deaktiviert, bleibt der Grund."""
        if not self.disabled:
            self._member(_KEY.DISABLED_BY).set(DISABLED_BY_USER)

    # Device Manager

    @property
    def is_merged(self) -> bool:
        """Ist in ein anderes Gerät zusammengefasst."""
        return self.get(_KEY.MERGED_INTO_ID) is not None

    def is_expired(self, now: datetime) -> bool:
        """Seit ``deleted_at`` sind ``DELETED_KEEP_DAYS`` Tage vergangen."""
        deleted_at = self.get(_KEY.DELETED_AT)
        return deleted_at is not None and now - deleted_at >= timedelta(days=DELETED_KEEP_DAYS)

    def merge_into(self, target_id: str) -> None:
        """In ein anderes Gerät zusammenfassen; nicht in sich selbst (``ErrorRule``)."""
        if target_id == self.id:
            raise ErrorRule(code="merge_into_self",
                            message=f"Gerät {self.id} kann nicht in sich selbst zusammengefasst werden")
        self._member(_KEY.MERGED_INTO_ID).set(target_id)

    def unmerge(self) -> None:
        """Zusammenfassen aufheben."""
        self._member(_KEY.MERGED_INTO_ID).set(None)

    def mark_deleted(self, now: datetime) -> None:
        """Gerät fehlt in HA; der erste bemerkte Zeitpunkt bleibt, die Daten bleiben."""
        member = self._member(_KEY.DELETED_AT)
        if member.value is None:
            member.set(now)

    def restore(self) -> None:
        """Gerät ist mit derselben ID wieder da."""
        self._member(_KEY.DELETED_AT).set(None)

    # Info

    def can_set_info(self, key: MemberKey[Info]) -> bool:
        """Nur die Info-Schlüssel aus ``DeviceMemberKey``."""
        return key in _KEY.INFOS

    def set_info(self,
                 key: MemberKey[Info],
                 value: str | None) -> None:
        """Wert setzen; welches ``Info``-Objekt entsteht, entscheidet die Info-Klasse."""
        member = self._info_member(key)
        member.set(member.value.set_value(value))

    def reset_info(self, key: MemberKey[Info]) -> None:
        """Eigene Änderung zurücknehmen (nur bei ``can_reset`` wirksam)."""
        member = self._info_member(key)
        member.set(member.value.reset())

    def accept_external_info(self,
                             key: MemberKey[Info],
                             value: str | None) -> None:
        """Die Integration hat den Wert in HA geändert.

        Nur ein überschriebener Wert speichert etwas von uns: ``value`` wird
        zum Original, der Sollwert bleibt. Sonst steht der Wert schon in HA.
        """
        member = self._info_member(key)
        info = member.value
        if isinstance(info, InfoOverridden):
            member.set(info.accept_external(value))

    def _info_member(self, key: MemberKey[Info]) -> Member[Info]:
        """Member einer Geräteinformation; fremder Schlüssel → ``ErrorRule("key_invalid")``."""
        if not self.can_set_info(key):
            raise ErrorRule(code="key_invalid",
                            message=f"{key.name} ist keine Geräteinformation")
        return self._member(key)
