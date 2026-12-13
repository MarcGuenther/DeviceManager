"""Eine Etage aus HA (Class Scheme.md, 2.6)."""

from typing import Final

from ...framework.error import ErrorRule
from ...framework.item import Item
from .item_floor__member_key import FloorMemberKey

NAME_MAX_LENGTH: Final = 50


class ItemFloor(Item):
    """``id`` ist die ID der Etage in HA; alle Member stammen aus HA."""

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

    @staticmethod
    def checked_name(name: str) -> str:
        """Name ohne Leerraum am Rand; nicht leer, höchstens ``NAME_MAX_LENGTH`` Zeichen.

        Statisch, weil ``SaveLoadAdapterFloor.create()`` den Namen prüft,
        bevor HA die ID vergibt.
        """
        name = name.strip()
        if not name:
            raise ErrorRule(code="name_empty",
                            message="Der Name darf nicht leer sein")
        if len(name) > NAME_MAX_LENGTH:
            raise ErrorRule(code="name_too_long",
                            message=f"Der Name darf höchstens {NAME_MAX_LENGTH} Zeichen haben")
        return name

    def rename(self, name: str) -> None:
        """Neuer Name nach ``checked_name()``; Eindeutigkeit prüft ``ServiceFloor``."""
        self._member(FloorMemberKey.NAME).set(self.checked_name(name))
