"""Eine Person aus HA mit unseren eigenen Daten (Class Scheme.md, 2.7).
Name, Bild und Icon ändert nur HA.
"""

from ...framework.converter import CONVERTER_JSON_STR_NULLABLE
from ...framework.item import Item
from .item_person__member_key import PersonMemberKey


class ItemPerson(Item):
    """Eine Person aus HA mit unseren eigenen Daten (Class Scheme.md, 2.7)."""

    # member
    # region
    ITEM_NAME = "Person"
    # endregion

    # getter
    # region
    @property
    def display_icon(self) -> str | None:
        """Eigenes Icon, sonst das aus HA, sonst ``None``."""
        return self.get(PersonMemberKey.OWN_ICON) or self.get(PersonMemberKey.ICON)
    # endregion

    # new
    # region
    def __init__(self, *,
                 id: str,
                 name: str,
                 picture: str | None,
                 icon: str | None,
                 color: str | None,
                 own_icon: str | None) -> None:
        """``id`` ist die feste ID der Person in HA.
        ``icon`` kommt aus HA, ``own_icon`` und ``color`` aus unserer Datei.
        """
        super().__init__(id=id)
        self._add_member(PersonMemberKey.NAME, name)
        self._add_member(PersonMemberKey.PICTURE, picture)
        self._add_member(PersonMemberKey.ICON, icon)
        self._add_member(PersonMemberKey.COLOR, color, CONVERTER_JSON_STR_NULLABLE)
        self._add_member(PersonMemberKey.OWN_ICON, own_icon, CONVERTER_JSON_STR_NULLABLE)
    # endregion
