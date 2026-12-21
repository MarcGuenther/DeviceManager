"""Soll eines gepflegten Labels (Class Scheme.md, 2.8.2).
„So soll das Label aussehen, und diese Geräte sollen es tragen.“
Kein Item, sondern ein unveränderliches Datenobjekt (C#: ``record``).
"""

from dataclasses import dataclass

from .item_label__enum_managed_label_kind import EnumManagedLabelKind


@dataclass(frozen=True)
class LabelWanted:
    """Soll eines gepflegten Labels (Class Scheme.md, 2.8.2)."""

    # member
    # region
    kind: EnumManagedLabelKind
    target_id: str
    base_name: str
    icon: str | None
    color: str | None
    device_ids: frozenset[str]
    # endregion
