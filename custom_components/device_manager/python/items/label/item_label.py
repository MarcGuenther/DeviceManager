"""Ein Label aus HA, normal oder vom Device Manager gepflegt (Class Scheme.md, 2.8).
Die drei DM-Member stehen nur zusammen in unserer Datei und brauchen deshalb keinen Converter.
"""

from typing import Final

from ...framework.item import Item
from ...framework.naming import checked_name
from .item_label__enum_managed_label_kind import EnumManagedLabelKind
from .item_label__member_key import LabelMemberKey


class ItemLabel(Item):
    """Ein Label aus HA, normal oder vom Device Manager gepflegt (Class Scheme.md, 2.8)."""

    # member
    # region
    ITEM_NAME = "Label"
    DESCRIPTION_MARK: Final = "Device Manager:"
    """Anfang unserer Beschreibungen, z. B. „Device Manager: Personenlabel“."""
    # endregion

    # getter
    # region
    @property
    def is_managed(self) -> bool:
        """[DM] Der Device Manager pflegt das Label (Person, Kategorie, Unterbereich)."""
        return self.get(LabelMemberKey.MANAGED_KIND) is not None

    @property
    def has_own_description(self) -> bool:
        """[HA] Die Beschreibung stammt von uns (beginnt mit ``DESCRIPTION_MARK``)."""
        description = self.get(LabelMemberKey.DESCRIPTION)
        return description is not None and description.startswith(self.DESCRIPTION_MARK)
    # endregion

    # new
    # region
    def __init__(self, *,
                 id: str,
                 name: str,
                 icon: str | None,
                 color: str | None,
                 description: str | None,
                 managed_kind: EnumManagedLabelKind | None,
                 managed_target_id: str | None,
                 created: bool) -> None:
        """``id`` ist die ID des Labels in HA. ``managed_kind`` und ``managed_target_id`` sagen, für wen wir es pflegen
        (``None`` = normales Label); ``created``: von uns angelegt, sonst übernommen.
        """
        super().__init__(id=id)
        self._add_member(LabelMemberKey.NAME, name)
        self._add_member(LabelMemberKey.ICON, icon)
        self._add_member(LabelMemberKey.COLOR, color)
        self._add_member(LabelMemberKey.DESCRIPTION, description)
        self._add_member(LabelMemberKey.MANAGED_KIND, managed_kind)
        self._add_member(LabelMemberKey.MANAGED_TARGET_ID, managed_target_id)
        self._add_member(LabelMemberKey.CREATED, created)
    # endregion

    # methods
    # region
    def rename(self, name: str) -> None:
        """[HA] Neuer Name nach ``checked_name()``, ohne Prüfung auf Eindeutigkeit."""
        self._member(LabelMemberKey.NAME).set(checked_name(name))

    def manage(self, kind: EnumManagedLabelKind, target_id: str, created: bool) -> None:
        """[DM] Ab jetzt gepflegt; ``created`` = wir haben es angelegt (sonst übernommen)."""
        self._member(LabelMemberKey.MANAGED_KIND).set(kind)
        self._member(LabelMemberKey.MANAGED_TARGET_ID).set(target_id)
        self._member(LabelMemberKey.CREATED).set(created)

    def release(self) -> None:
        """[DM] Wieder ein normales Label; die Beschreibung in HA bleibt."""
        self._member(LabelMemberKey.MANAGED_KIND).set(None)
        self._member(LabelMemberKey.MANAGED_TARGET_ID).set(None)
        self._member(LabelMemberKey.CREATED).set(False)
    # endregion
