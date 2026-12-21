"""Ein Unterbereich, den es nur im Device Manager gibt (Class Scheme.md, 2.5)."""

from typing import Final

from ...framework.converter import CONVERTER_JSON_STR, CONVERTER_JSON_STR_NULLABLE
from ...framework.error import ErrorRule
from ...framework.item import Item
from ...framework.naming import checked_name
from ..settings.item_settings__enum_subarea_mode import EnumSubareaMode
from .item_sub_area__member_key import SubAreaMemberKey


class ItemSubArea(Item):
    """Ein Unterbereich, den es nur im Device Manager gibt (Class Scheme.md, 2.5)."""

    # member
    # region
    ITEM_NAME = "Unterbereich"
    PREFIX_SEPARATOR: Final = " · "
    """Steht im Namen des HA-Bereichs zwischen Haupt- und Unterbereich (Modus ``prefixed``)."""
    # endregion

    # getter
    # region
    @property
    def is_area(self) -> bool:
        """[DM] Hat einen eigenen HA-Bereich."""
        return self.get(SubAreaMemberKey.HA_AREA_ID) is not None
    # endregion

    # new
    # region
    def __init__(self, *,
                 id: str,
                 parent_id: str,
                 ha_area_id: str | None,
                 name: str,
                 icon: str | None,
                 color: str | None,
                 ha_name: str | None) -> None:
        """``id`` ist in allen Modi unsere eigene ID; bei älteren Einträgen gleicht sie der ID des HA-Bereichs (2.5.1).
        ``ha_area_id`` zeigt auf den eigenen HA-Bereich (Modi ``prefixed``, ``own_name``), ``ha_name`` ist der
        Name, den wir dort zuletzt gesetzt haben (2.5.3).
        """
        super().__init__(id=id)
        self._add_member(SubAreaMemberKey.PARENT_ID, parent_id, CONVERTER_JSON_STR)
        self._add_member(SubAreaMemberKey.HA_AREA_ID, ha_area_id, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(SubAreaMemberKey.NAME, name, CONVERTER_JSON_STR)
        self._add_member(SubAreaMemberKey.ICON, icon, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(SubAreaMemberKey.COLOR, color, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(SubAreaMemberKey.HA_NAME, ha_name, CONVERTER_JSON_STR_NULLABLE)
    # endregion

    # methods
    # region
    def ha_base_name(self, *, parent_name: str, mode: EnumSubareaMode) -> str:
        """[DM] Name des HA-Bereichs ohne Zähler.
        ``prefixed`` → „Schlafzimmer · Bett links“, ``own_name`` → „Bett links“; in den übrigen Modi gibt es
        keinen HA-Bereich → ``ErrorRule``.
        """
        name = self.get(SubAreaMemberKey.NAME)
        if mode == EnumSubareaMode.PREFIXED: return f"{parent_name}{self.PREFIX_SEPARATOR}{name}"
        if mode == EnumSubareaMode.OWN_NAME: return name
        raise ErrorRule(code="mode_without_area", message=f"Im Modus {mode} hat ein Unterbereich keinen HA-Bereich")

    def is_renamed_in_ha(self, current_name: str) -> bool:
        """[DM] ``current_name`` (Name in HA) weicht von dem ab, den wir zuletzt gesetzt haben."""
        ha_name = self.get(SubAreaMemberKey.HA_NAME)
        return ha_name is not None and current_name != ha_name

    def rename(self, name: str) -> None:
        """[DM] Neuer Kurzname nach ``checked_name()``; der Name des HA-Bereichs bleibt dabei unverändert."""
        self._member(SubAreaMemberKey.NAME).set(checked_name(name))
    # endregion
