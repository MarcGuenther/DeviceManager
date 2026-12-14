"""Eine Etage aus HA (Class Scheme.md, 2.6)."""

from ...framework.item import Item
from ...framework.naming import checked_name
from .item_floor__member_key import FloorMemberKey


class ItemFloor(Item):
    """``id`` ist die ID der Etage in HA; alle Member stammen aus HA."""

    ITEM_NAME = "Etage"

    def __init__(self, *,
                 id: str,
                 name: str,
                 icon: str | None,
                 level: int | None) -> None:
        super().__init__(id=id)
        self._add_member(FloorMemberKey.NAME,
                         name)
        self._add_member(FloorMemberKey.ICON,
                         icon)
        self._add_member(FloorMemberKey.LEVEL,
                         level)

    def rename(self, name: str) -> None:
        """Neuer Name nach ``checked_name()``; Eindeutigkeit prüft ``ServiceFloor``."""
        self._member(FloorMemberKey.NAME).set(checked_name(name))
