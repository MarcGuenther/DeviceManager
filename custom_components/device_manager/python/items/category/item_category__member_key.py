"""Schlüssel der Member einer Kategorie.
``POSITION`` hält die Reihenfolge, weil unsere Datei Einträge nach ID ordnet und keine Listen kennt.
Je Ansicht ein ``OFFER_…`` statt eines Wörterbuchs: So zählt jeder Wert für sich als geändert.
"""

from typing import Final

from ...framework.item import EnumMemberSource, MemberKey, MemberKeySettable


class CategoryMemberKey:
    """Schlüssel der Member einer Kategorie."""

    # member
    # region
    NAME: Final = MemberKey[str](source=EnumMemberSource.DM, name="name")
    ICON: Final = MemberKeySettable[str](source=EnumMemberSource.DM, name="icon")
    PARENT_ID: Final = MemberKey[str | None](source=EnumMemberSource.DM, name="parent_id")
    POSITION: Final = MemberKeySettable[int](source=EnumMemberSource.DM, name="position")
    COLOR: Final = MemberKeySettable[str | None](source=EnumMemberSource.DM, name="color")
    HA_LABEL: Final = MemberKeySettable[bool | None](source=EnumMemberSource.DM, name="ha_label")
    OFFER_AREAS: Final = MemberKeySettable[bool | None](source=EnumMemberSource.DM, name="offer_areas")
    OFFER_LABELS: Final = MemberKeySettable[bool | None](source=EnumMemberSource.DM, name="offer_labels")
    OFFER_PERSONS: Final = MemberKeySettable[bool | None](source=EnumMemberSource.DM, name="offer_persons")

    OFFERS: Final[frozenset[MemberKeySettable[bool | None]]] = frozenset({OFFER_AREAS, OFFER_LABELS, OFFER_PERSONS})
    # endregion
