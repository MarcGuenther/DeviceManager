"""Ein Gerät aus HA mit den Daten des Device Managers.
Kennt seine Entitäten nicht: Zu welchem Gerät eine Entität gehört, steht nur an der Entität.
"""

from datetime import datetime
from typing import Final
from urllib.parse import SplitResult, urlsplit

from ...const import DOMAIN
from ...framework.converter import CONVERTER_JSON_STR_NULLABLE
from ...framework.error import ErrorRule
from ...framework.ha import EnumDeviceEntryDisabler, EnumDeviceEntryType
from ...framework.item import ItemDeletable, Member, MemberKey
from ...framework.naming import checked_name
from ..info.converter_json_info import CONVERTER_JSON_INFO
from ..info.info import Info
from ..info.info_overridden import InfoOverridden
from .item_device__member_key import DeviceMemberKey


class ItemDevice(ItemDeletable):
    """Ein Gerät aus HA mit den Daten des Device Managers."""

    # member
    # region
    ITEM_NAME = "Gerät"
    _URL_SCHEMES: Final = frozenset({"http", "https", "homeassistant"})
    """Andere lehnt HA für die Konfigurations-URL ab."""
    # endregion

    # getter
    # region
    @property
    def effective_area(self) -> str | None:
        """Unterbereich, falls gesetzt, sonst HA-Bereich."""
        sub_area_id = self.get(DeviceMemberKey.SUB_AREA_ID)
        if sub_area_id is not None: return sub_area_id
        return self.get(DeviceMemberKey.AREA_ID)

    @property
    def display_name(self) -> str:
        """[HA] ``name_by_user``, sonst ``name``."""
        name_by_user = self.get(DeviceMemberKey.NAME_BY_USER)
        if name_by_user is not None: return name_by_user
        return self.get(DeviceMemberKey.NAME)

    @property
    def disabled(self) -> bool:
        """[HA] In HA deaktiviert."""
        return self.get(DeviceMemberKey.DISABLED_BY) is not None

    @property
    def is_own(self) -> bool:
        """[HA] Vom Device Manager selbst angelegt."""
        return self.get(DeviceMemberKey.INTEGRATION_ID) == DOMAIN

    @property
    def can_delete(self) -> bool:
        """[HA] Nur eigene Geräte dürfen gelöscht werden."""
        return self.is_own

    @property
    def can_enable(self) -> bool:
        """[HA] Nicht, solange der Integrationseintrag deaktiviert ist."""
        return self.get(DeviceMemberKey.DISABLED_BY) != EnumDeviceEntryDisabler.CONFIG_ENTRY

    @property
    def is_merged(self) -> bool:
        """[DM] Ist in ein anderes Gerät zusammengefasst."""
        return self.get(DeviceMemberKey.MERGED_INTO_ID) is not None
    # endregion

    # new
    # region
    def __init__(self, *,
                 id: str,
                 exists: bool,
                 name: str,
                 name_by_user: str | None,
                 area_id: str | None,
                 via_device_id: str | None,
                 entry_type: EnumDeviceEntryType | None,
                 label_ids: frozenset[str],
                 disabled_by: EnumDeviceEntryDisabler | None,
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
                 serial_number: Info,
                 configuration_url: Info) -> None:
        """``id`` ist die Geräte-ID von HA.
        Fehlt das Gerät in HA (``exists`` ist ``False``), sind die HA-Member leer.
        """
        super().__init__(id=id, exists=exists, deleted_at=deleted_at)
        self._add_member(DeviceMemberKey.NAME, name)
        self._add_member(DeviceMemberKey.NAME_BY_USER, name_by_user)
        self._add_member(DeviceMemberKey.AREA_ID, area_id)
        self._add_member(DeviceMemberKey.VIA_DEVICE_ID, via_device_id)
        self._add_member(DeviceMemberKey.ENTRY_TYPE, entry_type)
        self._add_member(DeviceMemberKey.LABEL_IDS, label_ids)
        self._add_member(DeviceMemberKey.DISABLED_BY, disabled_by)
        self._add_member(DeviceMemberKey.INTEGRATION_ID, integration_id)
        self._add_member(DeviceMemberKey.CATEGORY_ID, category_id, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(DeviceMemberKey.MERGED_INTO_ID, merged_into_id, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(DeviceMemberKey.PERSON_ID, person_id, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(DeviceMemberKey.SUB_AREA_ID, sub_area_id, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(DeviceMemberKey.DESCRIPTION, description, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(DeviceMemberKey.MANUFACTURER, manufacturer, CONVERTER_JSON_INFO)
        self._add_member(DeviceMemberKey.MODEL, model, CONVERTER_JSON_INFO)
        self._add_member(DeviceMemberKey.MODEL_ID, model_id, CONVERTER_JSON_INFO)
        self._add_member(DeviceMemberKey.SW_VERSION, sw_version, CONVERTER_JSON_INFO)
        self._add_member(DeviceMemberKey.HW_VERSION, hw_version, CONVERTER_JSON_INFO)
        self._add_member(DeviceMemberKey.SERIAL_NUMBER, serial_number, CONVERTER_JSON_INFO)
        self._add_member(DeviceMemberKey.CONFIGURATION_URL, configuration_url, CONVERTER_JSON_INFO)
    # endregion

    # methods
    # region
    def rename(self, name: str) -> None:
        """[HA] Neuer Name nach ``checked_name()``: bei eigenen Geräten ``name``, sonst ``name_by_user``."""
        checked = checked_name(name)
        if self.is_own:
            self._member(DeviceMemberKey.NAME).set(checked)
        else:
            self._member(DeviceMemberKey.NAME_BY_USER).set(checked)

    def reset_name(self) -> None:
        """[HA] Vom Nutzer vergebenen Namen löschen; angezeigt wird wieder ``name``."""
        self._member(DeviceMemberKey.NAME_BY_USER).set(None)

    def set_via_device(self, via_device_id: str | None) -> None:
        """[HA] „Verbunden über“ setzen oder leeren, ohne Prüfung, ob es das Gerät gibt.
        Nur bei eigenen Geräten und nicht auf das Gerät selbst (``ErrorRule``).
        """
        self._check_own("Verbunden über")
        if via_device_id == self.id:
            raise ErrorRule(code="via_self", message="Ein Gerät kann nicht über sich selbst verbunden sein")
        self._member(DeviceMemberKey.VIA_DEVICE_ID).set(via_device_id)

    def set_entry_type(self, entry_type: EnumDeviceEntryType | None) -> None:
        """[HA] Gerätetyp setzen, ``None`` = normales Gerät; nur bei eigenen Geräten und nie ``UNKNOWN``."""
        self._check_own("Gerätetyp")
        if entry_type is EnumDeviceEntryType.UNKNOWN:
            raise ErrorRule(code="entry_type_invalid", message="Diesen Gerätetyp gibt es nicht")
        self._member(DeviceMemberKey.ENTRY_TYPE).set(entry_type)

    def add_labels(self, label_ids: frozenset[str]) -> None:
        """[HA] Labels ergänzen, ohne Schutz gepflegter Labels."""
        member = self._member(DeviceMemberKey.LABEL_IDS)
        member.set(member.value | label_ids)

    def remove_labels(self, label_ids: frozenset[str]) -> None:
        """[HA] Labels entfernen, ohne Schutz gepflegter Labels."""
        member = self._member(DeviceMemberKey.LABEL_IDS)
        member.set(member.value - label_ids)

    def enable(self) -> None:
        """[HA] Aktivieren; nur wenn ``can_enable``, sonst ``ErrorRule``."""
        if not self.can_enable:
            raise ErrorRule(code="enable_blocked", message=f"Gerät {self.id}: erst die Integration in HA aktivieren")
        self._member(DeviceMemberKey.DISABLED_BY).set(None)

    def disable(self) -> None:
        """[HA] Durch den Nutzer deaktivieren; ist das Gerät schon deaktiviert, bleibt der Grund.
        Sonst ginge verloren, dass erst die Integration aktiviert werden muss.
        """
        if not self.disabled:
            self._member(DeviceMemberKey.DISABLED_BY).set(EnumDeviceEntryDisabler.USER)

    def merge_into(self, target_id: str) -> None:
        """[DM] In ein anderes Gerät zusammenfassen; nicht in sich selbst (``ErrorRule``)."""
        if target_id == self.id:
            raise ErrorRule(code="merge_into_self",
                            message=f"Gerät {self.id} kann nicht in sich selbst zusammengefasst werden")
        self._member(DeviceMemberKey.MERGED_INTO_ID).set(target_id)

    def unmerge(self) -> None:
        """[DM] Zusammenfassen aufheben."""
        self._member(DeviceMemberKey.MERGED_INTO_ID).set(None)

    def can_set_info(self, key: MemberKey[Info]) -> bool:
        """[INFO] Nur die Info-Schlüssel aus ``DeviceMemberKey``."""
        return key in DeviceMemberKey.INFOS

    def set_info(self, key: MemberKey[Info], value: str | None) -> None:
        """[INFO] Wert setzen; welches ``Info``-Objekt entsteht, entscheidet die Info-Klasse.
        Eine Konfigurations-URL, die HA nicht annimmt → ``ErrorRule("url_invalid")``.
        """
        member = self._info_member(key)
        if key == DeviceMemberKey.CONFIGURATION_URL and value is not None and not self._is_valid_url(value):
            raise ErrorRule(code="url_invalid",
                            message="Die Konfigurations-URL muss mit http://, https:// oder homeassistant:// beginnen "
                                    "und eine Adresse enthalten, z. B. http://192.168.1.10")
        member.set(member.value.set_value(value))

    def reset_info(self, key: MemberKey[Info]) -> None:
        """[INFO] Eigene Änderung zurücknehmen (nur bei ``can_reset`` wirksam)."""
        member = self._info_member(key)
        member.set(member.value.reset())

    def accept_external_info(self, key: MemberKey[Info], value: str | None) -> None:
        """[INFO] Die Integration hat den Wert in HA geändert.
        Nur ein überschriebener Wert speichert etwas von uns: ``value`` wird
        zum Original, der Sollwert bleibt. Sonst steht der Wert schon in HA.
        """
        member = self._info_member(key)
        info = member.value
        if isinstance(info, InfoOverridden):
            member.set(info.accept_external(value))

    def _check_own(self, label: str) -> None:
        """[HA] Kein eigenes Gerät → ``ErrorRule("not_own")``; ``label`` ist der angezeigte Name der Eigenschaft."""
        if not self.is_own:
            raise ErrorRule(code="not_own",
                            message=f"„{label}“ lässt sich nur bei eigenen Geräten des Device Managers ändern")

    def _is_valid_url(self, url: str) -> bool:
        """[INFO] Erlaubtes Schema und ein Host, ohne Leerraum."""
        if any(character.isspace() for character in url): return False
        try:
            parts: SplitResult = urlsplit(url)
            parts.port  # noqa: B018 – wirft bei ungültigem Port
        except ValueError:
            return False
        return parts.scheme in self._URL_SCHEMES and bool(parts.hostname)

    def _info_member(self, key: MemberKey[Info]) -> Member[Info]:
        """[INFO] Member einer Geräteinformation; fremder Schlüssel → ``ErrorRule("key_invalid")``."""
        if not self.can_set_info(key):
            raise ErrorRule(code="key_invalid", message=f"{key.name} ist keine Geräteinformation")
        return self._member(key)
    # endregion
