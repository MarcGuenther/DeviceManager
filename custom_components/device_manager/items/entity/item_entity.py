"""Eine Entität aus HA mit den Daten des Device Managers (Class Scheme.md, 2.3)."""

from datetime import datetime, timedelta
from typing import Final

from ...const import DELETED_KEEP_DAYS
from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_DATETIME_NULLABLE
from ...framework.error import ErrorRule
from ...framework.ha import EnumRegistryEntryDisabler
from ...framework.item import Item, Member, MemberKey
from ..info.converter_json_info import CONVERTER_JSON_INFO
from ..info.info import Info
from ..info.info_overridden import InfoOverridden
from .item_entity__member_key import EntityMemberKey

_KEY: Final = EntityMemberKey
CATEGORIES: Final = (None, "config", "diagnostic")


class ItemEntity(Item):
    """``id`` ist die Registry-ID von HA; baut nur ``SaveLoadAdapterEntity``.

    Fehlt die Entität in HA (``exists`` ist ``False``), sind die HA-Member leer.
    """

    def __init__(self, *,
                 id: str,
                 exists: bool,
                 entity_id: str,
                 name: str | None,
                 original_name: str | None,
                 icon: str | None,
                 original_icon: str | None,
                 label_ids: frozenset[str],
                 disabled_by: EnumRegistryEntryDisabler | None,
                 hidden_by: str | None,
                 device_pinned: bool,
                 deleted_at: datetime | None,
                 device_id: Info,
                 entity_category: Info) -> None:
        super().__init__(id=id)
        self._exists: Final = exists
        self._add_member(_KEY.ENTITY_ID,
                         entity_id)
        self._add_member(_KEY.NAME,
                         name)
        self._add_member(_KEY.ORIGINAL_NAME,
                         original_name)
        self._add_member(_KEY.ICON,
                         icon)
        self._add_member(_KEY.ORIGINAL_ICON,
                         original_icon)
        self._add_member(_KEY.LABEL_IDS,
                         label_ids)
        self._add_member(_KEY.DISABLED_BY,
                         disabled_by)
        self._add_member(_KEY.HIDDEN_BY,
                         hidden_by)
        self._add_member(_KEY.DEVICE_PINNED,
                         device_pinned,
                         CONVERTER_JSON_BOOL)
        self._add_member(_KEY.DELETED_AT,
                         deleted_at,
                         CONVERTER_JSON_DATETIME_NULLABLE)
        self._add_member(_KEY.DEVICE_ID,
                         device_id,
                         CONVERTER_JSON_INFO)
        self._add_member(_KEY.ENTITY_CATEGORY,
                         entity_category,
                         CONVERTER_JSON_INFO)

    # Home Assistant

    @property
    def display_name(self) -> str | None:
        """``name``, sonst ``original_name``."""
        name = self.get(_KEY.NAME)
        if name is not None:
            return name
        return self.get(_KEY.ORIGINAL_NAME)

    @property
    def display_icon(self) -> str | None:
        """``icon``, sonst ``original_icon``."""
        icon = self.get(_KEY.ICON)
        if icon is not None:
            return icon
        return self.get(_KEY.ORIGINAL_ICON)

    @property
    def disabled(self) -> bool:
        """In HA deaktiviert."""
        return self.get(_KEY.DISABLED_BY) is not None

    @property
    def hidden(self) -> bool:
        """In HA ausgeblendet."""
        return self.get(_KEY.HIDDEN_BY) is not None

    @property
    def exists(self) -> bool:
        """Gibt es die Entität gerade in HA?"""
        return self._exists

    def add_labels(self, label_ids: frozenset[str]) -> None:
        """Labels ergänzen; den Schutz gepflegter Labels übernimmt ``ServiceEntity``."""
        member = self._member(_KEY.LABEL_IDS)
        member.set(member.value | label_ids)

    def remove_labels(self, label_ids: frozenset[str]) -> None:
        """Labels entfernen; den Schutz gepflegter Labels übernimmt ``ServiceEntity``."""
        member = self._member(_KEY.LABEL_IDS)
        member.set(member.value - label_ids)

    # Device Manager

    @property
    def home_device_id(self) -> str | None:
        """Gerät, das die Integration vergeben hat (Original im Info ``device_id``, 2.3.4)."""
        return self.get(_KEY.DEVICE_ID).reset().value

    def is_expired(self, now: datetime) -> bool:
        """Seit ``deleted_at`` sind ``DELETED_KEEP_DAYS`` Tage vergangen."""
        deleted_at = self.get(_KEY.DELETED_AT)
        return deleted_at is not None and now - deleted_at >= timedelta(days=DELETED_KEEP_DAYS)

    def mark_deleted(self, now: datetime) -> None:
        """Entität fehlt in HA; der erste bemerkte Zeitpunkt bleibt, die Daten bleiben."""
        member = self._member(_KEY.DELETED_AT)
        if member.value is None:
            member.set(now)

    def restore(self) -> None:
        """Entität ist mit derselben ID wieder da."""
        self._member(_KEY.DELETED_AT).set(None)

    # Info

    def can_set_info(self, key: MemberKey[Info]) -> bool:
        """``DEVICE_ID`` und ``ENTITY_CATEGORY`` (2.3.4)."""
        return key in _KEY.INFOS

    def set_category(self, category: str | None) -> None:
        """Kategorie in HA: ``None``, ``config`` oder ``diagnostic`` (2.3.4).

        Gleich dem Wert der Integration → nicht mehr überschrieben.
        """
        if category not in CATEGORIES:
            raise ErrorRule(code="value_invalid",
                            message=f"Unbekannte Entitätskategorie: {category}")
        self.set_info(_KEY.ENTITY_CATEGORY,
                      category)

    def set_info(self,
                 key: MemberKey[Info],
                 value: str | None) -> None:
        """Wert setzen; welches ``Info``-Objekt entsteht, entscheidet die Info-Klasse."""
        member = self._settable_info_member(key)
        member.set(member.value.set_value(value))

    def reset_info(self, key: MemberKey[Info]) -> None:
        """Eigene Änderung zurücknehmen (nur bei ``can_reset`` wirksam)."""
        member = self._settable_info_member(key)
        member.set(member.value.reset())

    def accept_external_info(self,
                             key: MemberKey[Info],
                             value: str | None) -> None:
        """Die Integration hat den Wert in HA geändert (alle Info-Schlüssel).

        Nur ein überschriebener Wert speichert etwas von uns: ``value`` wird
        zum Original, der Sollwert bleibt. Sonst steht der Wert schon in HA.
        """
        if key not in _KEY.INFOS:
            raise _key_invalid(key)
        member: Member[Info] = self._member(key)
        info = member.value
        if isinstance(info, InfoOverridden):
            member.set(info.accept_external(value))

    def _settable_info_member(self, key: MemberKey[Info]) -> Member[Info]:
        """Member einer setzbaren Info; sonst ``ErrorRule("key_invalid")``."""
        if not self.can_set_info(key):
            raise _key_invalid(key)
        return self._member(key)


def _key_invalid(key: MemberKey[Info]) -> ErrorRule:
    return ErrorRule(code="key_invalid",
                     message=f"{key.name} lässt sich an einer Entität nicht setzen")
