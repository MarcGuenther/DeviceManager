"""Eine Person aus HA mit unseren eigenen Daten (Class Scheme.md, 2.7)."""

from ...framework.converter import CONVERTER_JSON_STR_NULLABLE
from ...framework.item import Item
from .item_person__member_key import PersonMemberKey


class ItemPerson(Item):
    """``id`` ist die feste ID der Person in HA; Name, Bild und Icon ändert nur HA."""

    ITEM_NAME = "Person"

    def __init__(self, *,
                 id: str,
                 name: str,
                 picture: str | None,
                 icon: str | None,
                 color: str | None,
                 own_icon: str | None) -> None:
        super().__init__(id=id)
        self._add_member(PersonMemberKey.NAME,
                         name)
        self._add_member(PersonMemberKey.PICTURE,
                         picture)
        self._add_member(PersonMemberKey.ICON,
                         icon)
        self._add_member(PersonMemberKey.COLOR,
                         color,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(PersonMemberKey.OWN_ICON,
                         own_icon,
                         CONVERTER_JSON_STR_NULLABLE)

    @property
    def display_icon(self) -> str | None:
        """Eigenes Icon, sonst das aus HA, sonst ``None`` (Label nimmt dann ``mdi:account``)."""
        return self.get(PersonMemberKey.OWN_ICON) or self.get(PersonMemberKey.ICON)
