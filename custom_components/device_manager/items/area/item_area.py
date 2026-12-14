"""Ein Bereich aus HA (Class Scheme.md, 2.5)."""

from ...framework.item import Item
from ...framework.naming import checked_name
from .item_area__member_key import AreaMemberKey


class ItemArea(Item):
    """``id`` ist die ID des Bereichs in HA; alle Member stammen aus HA.

    Auch der HA-Bereich eines Unterbereichs ist ein ``ItemArea`` (2.5.1).
    """

    ITEM_NAME = "Bereich"

    def __init__(self, *,
                 id: str,
                 name: str,
                 icon: str | None,
                 floor_id: str | None) -> None:
        super().__init__(id=id)
        self._add_member(AreaMemberKey.NAME,
                         name)
        self._add_member(AreaMemberKey.ICON,
                         icon)
        self._add_member(AreaMemberKey.FLOOR_ID,
                         floor_id)

    def rename(self, name: str) -> None:
        """Neuer Name nach ``checked_name()``; Eindeutigkeit prüfen ``ServiceArea`` und ``SyncArea``."""
        self._member(AreaMemberKey.NAME).set(checked_name(name))
