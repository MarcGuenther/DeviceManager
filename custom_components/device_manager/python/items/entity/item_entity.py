"""Eine Entität aus HA mit den Daten des Device Managers (Class Scheme.md, 2.3)."""

from datetime import datetime
from typing import Final

from ...framework.converter import CONVERTER_JSON_BOOL
from ...framework.error import ErrorRule
from ...framework.ha import EnumRegistryEntryDisabler
from ...framework.item import ItemDeletable, Member, MemberKey
from ..info.converter_json_info import CONVERTER_JSON_INFO
from ..info.info import Info
from ..info.info_overridden import InfoOverridden
from .item_entity__member_key import EntityMemberKey


class ItemEntity(ItemDeletable):
    """Eine Entität aus HA mit den Daten des Device Managers (Class Scheme.md, 2.3)."""

    # member
    # region
    ITEM_NAME = "Entität"
    CATEGORIES: Final = (None, "config", "diagnostic")
    """Entitätskategorien, die HA kennt (2.3.4)."""
    # endregion

    # getter
    # region

    @property
    def display_name(self) -> str | None:
        """[HA] ``name``, sonst ``original_name``."""
        name = self.get(EntityMemberKey.NAME)
        if name is not None: return name
        return self.get(EntityMemberKey.ORIGINAL_NAME)

    @property
    def display_icon(self) -> str | None:
        """[HA] ``icon``, sonst ``original_icon``."""
        icon = self.get(EntityMemberKey.ICON)
        if icon is not None: return icon
        return self.get(EntityMemberKey.ORIGINAL_ICON)

    @property
    def disabled(self) -> bool:
        """[HA] In HA deaktiviert."""
        return self.get(EntityMemberKey.DISABLED_BY) is not None

    @property
    def hidden(self) -> bool:
        """[HA] In HA ausgeblendet."""
        return self.get(EntityMemberKey.HIDDEN_BY) is not None

    @property
    def home_device_id(self) -> str | None:
        """[INFO] Gerät, das die Integration vergeben hat (Original von ``DEVICE_ID``, 2.3.4)."""
        return self.get(EntityMemberKey.DEVICE_ID).reset().value
    # endregion

    # new
    # region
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
        """``id`` ist die Registry-ID von HA, ``entity_id`` die sichtbare ID.
        Fehlt die Entität in HA (``exists`` ist ``False``), sind die HA-Member leer.
        """
        super().__init__(id=id, exists=exists, deleted_at=deleted_at)
        self._add_member(EntityMemberKey.ENTITY_ID, entity_id)
        self._add_member(EntityMemberKey.NAME, name)
        self._add_member(EntityMemberKey.ORIGINAL_NAME, original_name)
        self._add_member(EntityMemberKey.ICON, icon)
        self._add_member(EntityMemberKey.ORIGINAL_ICON, original_icon)
        self._add_member(EntityMemberKey.LABEL_IDS, label_ids)
        self._add_member(EntityMemberKey.DISABLED_BY, disabled_by)
        self._add_member(EntityMemberKey.HIDDEN_BY, hidden_by)
        self._add_member(EntityMemberKey.DEVICE_PINNED, device_pinned, CONVERTER_JSON_BOOL)
        self._add_member(EntityMemberKey.DEVICE_ID, device_id, CONVERTER_JSON_INFO)
        self._add_member(EntityMemberKey.ENTITY_CATEGORY, entity_category, CONVERTER_JSON_INFO)
    # endregion

    # methods
    # region
    def add_labels(self, label_ids: frozenset[str]) -> None:
        """[HA] Labels ergänzen, ohne Schutz gepflegter Labels."""
        member = self._member(EntityMemberKey.LABEL_IDS)
        member.set(member.value | label_ids)

    def remove_labels(self, label_ids: frozenset[str]) -> None:
        """[HA] Labels entfernen, ohne Schutz gepflegter Labels."""
        member = self._member(EntityMemberKey.LABEL_IDS)
        member.set(member.value - label_ids)

    def can_set_info(self, key: MemberKey[Info]) -> bool:
        """[INFO] Nur die Info-Schlüssel aus ``EntityMemberKey`` (2.3.4)."""
        return key in EntityMemberKey.INFOS

    def set_category(self, category: str | None) -> None:
        """[INFO] Kategorie in HA: ``None``, ``config`` oder ``diagnostic`` (2.3.4).
        Gleich dem Wert der Integration → nicht mehr überschrieben.
        """
        if category not in self.CATEGORIES:
            raise ErrorRule(code="value_invalid", message=f"Unbekannte Entitätskategorie: {category}")
        self.set_info(EntityMemberKey.ENTITY_CATEGORY, category)

    def set_info(self, key: MemberKey[Info], value: str | None) -> None:
        """[INFO] Wert setzen; welches ``Info``-Objekt entsteht, entscheidet die Info-Klasse."""
        member = self._settable_info_member(key)
        member.set(member.value.set_value(value))

    def reset_info(self, key: MemberKey[Info]) -> None:
        """[INFO] Eigene Änderung zurücknehmen (nur bei ``can_reset`` wirksam)."""
        member = self._settable_info_member(key)
        member.set(member.value.reset())

    def accept_external_info(self, key: MemberKey[Info], value: str | None) -> None:
        """[INFO] Die Integration hat den Wert in HA geändert.
        Nur ein überschriebener Wert speichert etwas von uns: ``value`` wird
        zum Original, der Sollwert bleibt. Sonst steht der Wert schon in HA.
        """
        if key not in EntityMemberKey.INFOS:
            raise _key_invalid(key)
        member: Member[Info] = self._member(key)
        info = member.value
        if isinstance(info, InfoOverridden):
            member.set(info.accept_external(value))

    def _settable_info_member(self, key: MemberKey[Info]) -> Member[Info]:
        """[INFO] Member einer setzbaren Info; sonst ``ErrorRule("key_invalid")``."""
        if not self.can_set_info(key):
            raise _key_invalid(key)
        return self._member(key)
    # endregion


def _key_invalid(key: MemberKey[Info]) -> ErrorRule:
    return ErrorRule(code="key_invalid", message=f"{key.name} lässt sich an einer Entität nicht setzen")
