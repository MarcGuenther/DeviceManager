"""Schlüssel der Member einer Kategorie (Class Scheme.md, 2.4)."""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable

_DM: Final = EnumMemberSource.DM


class CategoryMemberKey:
    """Je Member eine Konstante; eine Kategorie hat nur DM-Member (C#: ``static readonly``)."""

    NAME: Final = MemberKey[str](source=_DM,
                                 name="name")
    ICON: Final = MemberKeySettable[str](source=_DM,
                                         name="icon")
    PARENT_ID: Final = MemberKey[str | None](source=_DM,
                                             name="parent_id")
    POSITION: Final = MemberKeySettable[int](source=_DM,
                                             name="position")
    COLOR: Final = MemberKeySettable[str | None](source=_DM,
                                                 name="color")
    HA_LABEL: Final = MemberKeySettable[bool | None](source=_DM,
                                                     name="ha_label")
    OFFER_AREAS: Final = MemberKeySettable[bool | None](source=_DM,
                                                        name="offer_areas")
    OFFER_LABELS: Final = MemberKeySettable[bool | None](source=_DM,
                                                         name="offer_labels")
    OFFER_PERSONS: Final = MemberKeySettable[bool | None](source=_DM,
                                                          name="offer_persons")

    OFFERS: Final[frozenset[MemberKeySettable[bool | None]]] = frozenset({OFFER_AREAS,
                                                                          OFFER_LABELS,
                                                                          OFFER_PERSONS})
