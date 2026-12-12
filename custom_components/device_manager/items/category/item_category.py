"""Eine Kategorie im Baum der Kategorien (Class Scheme.md, 2.4)."""

from typing import Final

from ...framework.converter import (CONVERTER_JSON_BOOL_NULLABLE,
                                    CONVERTER_JSON_INT,
                                    CONVERTER_JSON_STR,
                                    CONVERTER_JSON_STR_NULLABLE)
from ...framework.error import ErrorRule
from ...framework.item import Item, MemberKeySettable
from .item_category__member_key import CategoryMemberKey

NAME_MAX_LENGTH: Final = 50


class ItemCategory(Item):
    """Nur DM-Member; kennt ihre Eltern nicht, die Getter für geerbte Werte bekommen sie übergeben.

    ``ancestors`` beginnt beim Elternteil und endet bei der Hauptkategorie
    (``SaveLoadAdapterCategory.load_ancestors()``).
    """

    def __init__(self, *,
                 id: str,
                 name: str,
                 icon: str,
                 parent_id: str | None,
                 position: int,
                 color: str | None,
                 ha_label: bool | None,
                 offer_areas: bool | None,
                 offer_labels: bool | None,
                 offer_persons: bool | None) -> None:
        super().__init__(id=id)
        self._add_member(CategoryMemberKey.NAME,
                         name,
                         CONVERTER_JSON_STR)
        self._add_member(CategoryMemberKey.ICON,
                         icon,
                         CONVERTER_JSON_STR)
        self._add_member(CategoryMemberKey.PARENT_ID,
                         parent_id,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(CategoryMemberKey.POSITION,
                         position,
                         CONVERTER_JSON_INT)
        self._add_member(CategoryMemberKey.COLOR,
                         color,
                         CONVERTER_JSON_STR_NULLABLE)
        self._add_member(CategoryMemberKey.HA_LABEL,
                         ha_label,
                         CONVERTER_JSON_BOOL_NULLABLE)
        self._add_member(CategoryMemberKey.OFFER_AREAS,
                         offer_areas,
                         CONVERTER_JSON_BOOL_NULLABLE)
        self._add_member(CategoryMemberKey.OFFER_LABELS,
                         offer_labels,
                         CONVERTER_JSON_BOOL_NULLABLE)
        self._add_member(CategoryMemberKey.OFFER_PERSONS,
                         offer_persons,
                         CONVERTER_JSON_BOOL_NULLABLE)

    @property
    def is_top_level(self) -> bool:
        """Hauptkategorie: ohne Elternteil."""
        return self.get(CategoryMemberKey.PARENT_ID) is None

    def effective_ha_label(self, *,
                           ancestors: tuple["ItemCategory", ...]) -> bool:
        """Eigener Wert, sonst erster gesetzter Elternwert, sonst ``True``."""
        for category in (self, *ancestors):
            own = category.get(CategoryMemberKey.HA_LABEL)
            if own is not None:
                return own
        return True

    def effective_color(self, *,
                        ancestors: tuple["ItemCategory", ...],
                        default: str | None) -> str | None:
        """Eigener Wert, sonst erster gesetzter Elternwert, sonst ``default`` (Einstellung ``category_color``)."""
        for category in (self, *ancestors):
            own = category.get(CategoryMemberKey.COLOR)
            if own is not None:
                return own
        return default

    def effective_offer(self, *,
                        key: MemberKeySettable[bool | None],
                        ancestors: tuple["ItemCategory", ...]) -> bool:
        """Eigener Wert, sonst erster gesetzter Elternwert, sonst ``False``; ``key`` aus ``OFFERS``."""
        if key not in CategoryMemberKey.OFFERS:
            raise ErrorRule(code="offer_key_invalid",
                            message=f"{key.name} ist kein Schlüssel für „Geräte anbieten“")
        for category in (self, *ancestors):
            own = category.get(key)
            if own is not None:
                return own
        return False

    def rename(self, name: str) -> None:
        """Name ohne Leerraum am Rand; nicht leer, höchstens ``NAME_MAX_LENGTH`` Zeichen."""
        name = name.strip()
        if not name:
            raise ErrorRule(code="name_empty",
                            message="Der Name darf nicht leer sein")
        if len(name) > NAME_MAX_LENGTH:
            raise ErrorRule(code="name_too_long",
                            message=f"Der Name darf höchstens {NAME_MAX_LENGTH} Zeichen haben")
        self._member(CategoryMemberKey.NAME).set(name)

    def move_to(self, *,
                parent_id: str | None,
                position: int) -> None:
        """Neuer Elternteil und Platz; Kreise prüft ``ServiceCategory``."""
        self._member(CategoryMemberKey.PARENT_ID).set(parent_id)
        self._member(CategoryMemberKey.POSITION).set(position)
