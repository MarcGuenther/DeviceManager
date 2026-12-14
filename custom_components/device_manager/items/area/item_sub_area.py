"""Ein Unterbereich, den es nur im Device Manager gibt (Class Scheme.md, 2.5)."""

from typing import Final

from ...framework.converter import CONVERTER_JSON_STR, CONVERTER_JSON_STR_NULLABLE
from ...framework.error import ErrorRule
from ...framework.item import Item
from ...framework.naming import checked_name
from ..settings.item_settings__enum_subarea_mode import EnumSubareaMode
from .item_sub_area__member_key import SubAreaMemberKey

PREFIX_SEPARATOR: Final = " · "

_KEY: Final = SubAreaMemberKey


class ItemSubArea(Item):
    """Eigene ID (``uuid4().hex``) in allen Modi; ältere Einträge mit der ID des HA-Bereichs bleiben gültig (2.5.1).

    ``HA_AREA_ID`` zeigt auf den eigenen HA-Bereich (Modi ``prefixed``,
    ``own_name``), ``HA_NAME`` ist der Name, den ``SyncArea`` zuletzt dorthin
    geschrieben hat (2.5.3).
    """

    ITEM_NAME = "Unterbereich"

    def __init__(self, *,
                 id: str,
                 parent_id: str,
                 ha_area_id: str | None,
                 name: str,
                 icon: str | None,
                 color: str | None,
                 ha_name: str | None) -> None:
        super().__init__(id=id)
        self._add_member(_KEY.PARENT_ID,
                         parent_id,
                         CONVERTER_JSON_STR)
        self._add_member(_KEY.HA_AREA_ID,
                         ha_area_id,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.NAME,
                         name,
                         CONVERTER_JSON_STR)
        self._add_member(_KEY.ICON,
                         icon,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.COLOR,
                         color,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(_KEY.HA_NAME,
                         ha_name,
                         CONVERTER_JSON_STR_NULLABLE)

    @property
    def is_area(self) -> bool:
        """Hat einen eigenen HA-Bereich."""
        return self.get(_KEY.HA_AREA_ID) is not None

    def ha_base_name(self, *,
                     parent_name: str,
                     mode: EnumSubareaMode) -> str:
        """Name des HA-Bereichs ohne Zähler: ``prefixed`` → „Schlafzimmer · Bett links“, ``own_name`` → „Bett links“.

        Im Modus ``label`` gibt es keinen HA-Bereich → ``ErrorRule``.
        """
        name = self.get(_KEY.NAME)
        if mode == EnumSubareaMode.PREFIXED:
            return f"{parent_name}{PREFIX_SEPARATOR}{name}"
        if mode == EnumSubareaMode.OWN_NAME:
            return name
        raise ErrorRule(code="mode_without_area",
                        message=f"Im Modus {mode} hat ein Unterbereich keinen HA-Bereich")

    def is_renamed_in_ha(self, current_name: str) -> bool:
        """Der Name in HA weicht von dem ab, den ``SyncArea`` zuletzt geschrieben hat."""
        ha_name = self.get(_KEY.HA_NAME)
        return ha_name is not None and current_name != ha_name

    def rename(self, name: str) -> None:
        """Neuer Kurzname nach ``checked_name()``; den HA-Bereich zieht ``SyncArea`` nach."""
        self._member(_KEY.NAME).set(checked_name(name))
