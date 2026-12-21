"""Eine Etage aus HA (Class Scheme.md, 2.6).
Alle Member stammen aus HA.
"""

from ...framework.item import Item
from ...framework.naming import checked_name
from .item_floor__member_key import FloorMemberKey


class ItemFloor(Item):
    """Eine Etage aus HA (Class Scheme.md, 2.6)."""

    # member
    # region
    ITEM_NAME = "Etage"
    # endregion

    # new
    # region
    def __init__(self, *, id: str, name: str, icon: str | None, level: int | None) -> None:
        """``id`` ist die ID der Etage in HA, ``level`` das Stockwerk (``0`` = Erdgeschoss)."""
        super().__init__(id=id)
        self._add_member(FloorMemberKey.NAME, name)
        self._add_member(FloorMemberKey.ICON, icon)
        self._add_member(FloorMemberKey.LEVEL, level)
    # endregion

    # methods
    # region
    def rename(self, name: str) -> None:
        """[HA] Neuer Name nach ``checked_name()``, ohne Prüfung auf Eindeutigkeit."""
        self._member(FloorMemberKey.NAME).set(checked_name(name))
    # endregion
