"""Die Einstellungen des Device Managers als Item (Class Scheme.md, 2.2)."""

from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_STR_NULLABLE
from ...framework.item import Item
from .item_settings__enum_subarea_mode import CONVERTER_JSON_ENUM_SUBAREA_MODE, EnumSubareaMode
from .item_settings__member_key import SettingsMemberKey


class ItemSettings(Item):
    """Genau ein Eintrag mit der ID ``main``; nur fachliche Einstellungen, keine Zustände der Ansicht."""

    ITEM_NAME = "Einstellungen"

    def __init__(self, *,
                 id: str,
                 subarea_mode: EnumSubareaMode,
                 subarea_color: str | None,
                 person_labels: bool,
                 category_labels: bool,
                 category_color: str | None,
                 show_counts: bool) -> None:
        super().__init__(id=id)
        self._add_member(SettingsMemberKey.SUBAREA_MODE,
                         subarea_mode,
                         CONVERTER_JSON_ENUM_SUBAREA_MODE)
        self._add_member(SettingsMemberKey.SUBAREA_COLOR,
                         subarea_color,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(SettingsMemberKey.PERSON_LABELS,
                         person_labels,
                         CONVERTER_JSON_BOOL)
        self._add_member(SettingsMemberKey.CATEGORY_LABELS,
                         category_labels,
                         CONVERTER_JSON_BOOL)
        self._add_member(SettingsMemberKey.CATEGORY_COLOR,
                         category_color,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(SettingsMemberKey.SHOW_COUNTS,
                         show_counts,
                         CONVERTER_JSON_BOOL)

    @property
    def subareas_are_areas(self) -> bool:
        """Unterbereiche sind in HA eigene Bereiche (``PREFIXED``, ``OWN_NAME``)."""
        return self.get(SettingsMemberKey.SUBAREA_MODE) in {EnumSubareaMode.PREFIXED,
                                                            EnumSubareaMode.OWN_NAME}
