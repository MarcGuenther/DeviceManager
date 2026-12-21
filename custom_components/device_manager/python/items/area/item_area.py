"""Ein Bereich aus HA (Class Scheme.md, 2.5).
Alle Member stammen aus HA; auch der HA-Bereich eines Unterbereichs ist ein ``ItemArea`` (2.5.1).
"""

from ...framework.item import Item
from ...framework.naming import checked_name
from .item_area__member_key import AreaMemberKey


class ItemArea(Item):
    """Ein Bereich aus HA (Class Scheme.md, 2.5)."""

    # member
    # region
    ITEM_NAME = "Bereich"
    # endregion

    # new
    # region
    def __init__(self, *, id: str, name: str, icon: str | None, floor_id: str | None) -> None:
        """``id`` ist die ID des Bereichs in HA, ``floor_id`` seine Etage oder ``None``."""
        super().__init__(id=id)
        self._add_member(AreaMemberKey.NAME, name)
        self._add_member(AreaMemberKey.ICON, icon)
        self._add_member(AreaMemberKey.FLOOR_ID, floor_id)
    # endregion

    # methods
    # region
    def rename(self, name: str) -> None:
        """[HA] Neuer Name nach ``checked_name()``, ohne Prüfung auf Eindeutigkeit."""
        self._member(AreaMemberKey.NAME).set(checked_name(name))
    # endregion
