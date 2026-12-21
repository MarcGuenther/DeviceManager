"""Die Einstellungen des Device Managers als Item (Class Scheme.md, 2.2).
Genau ein Eintrag mit der ID ``main``; nur fachliche Einstellungen, keine Zustände der Ansicht.
"""

from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_STR_NULLABLE
from ...framework.item import Item
from .item_settings__enum_subarea_mode import CONVERTER_JSON_ENUM_SUBAREA_MODE, EnumSubareaMode
from .item_settings__member_key import SettingsMemberKey


class ItemSettings(Item):
    """Die Einstellungen des Device Managers als Item (Class Scheme.md, 2.2)."""

    # member
    # region
    ITEM_NAME = "Einstellungen"
    # endregion

    # getter
    # region
    @property
    def subareas_are_areas(self) -> bool:
        """[DM] Unterbereiche sind in HA eigene Bereiche (``PREFIXED``, ``OWN_NAME``)."""
        return self.get(SettingsMemberKey.SUBAREA_MODE) in {EnumSubareaMode.PREFIXED, EnumSubareaMode.OWN_NAME}
    # endregion

    # new
    # region
    def __init__(self, *,
                 id: str,
                 subarea_mode: EnumSubareaMode,
                 subarea_color: str | None,
                 person_labels: bool,
                 category_labels: bool,
                 category_color: str | None,
                 show_counts: bool) -> None:
        """``id`` ist immer ``main``; ``None`` bei einer Farbe heißt: keine Farbe."""
        super().__init__(id=id)
        self._add_member(SettingsMemberKey.SUBAREA_MODE, subarea_mode, CONVERTER_JSON_ENUM_SUBAREA_MODE)
        self._add_member(SettingsMemberKey.SUBAREA_COLOR, subarea_color, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(SettingsMemberKey.PERSON_LABELS, person_labels, CONVERTER_JSON_BOOL)
        self._add_member(SettingsMemberKey.CATEGORY_LABELS, category_labels, CONVERTER_JSON_BOOL)
        self._add_member(SettingsMemberKey.CATEGORY_COLOR, category_color, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(SettingsMemberKey.SHOW_COUNTS, show_counts, CONVERTER_JSON_BOOL)
    # endregion
