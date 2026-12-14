"""Ein Label aus HA, normal oder vom Device Manager gepflegt (Class Scheme.md, 2.8)."""

from typing import Final

from ...framework.item import Item
from ...framework.naming import checked_name
from .item_label__enum_managed_label_kind import EnumManagedLabelKind
from .item_label__member_key import LabelMemberKey

_KEY: Final = LabelMemberKey

DESCRIPTION_MARK: Final = "Device Manager:"
"""Anfang unserer Beschreibungen, z. B. „Device Manager: Personenlabel“."""


class ItemLabel(Item):
    """``id`` ist die ID des Labels in HA.

    Gepflegt ist es, wenn ``MANAGED_KIND`` gesetzt ist; die drei DM-Member
    stehen nur zusammen in unserer Datei und brauchen deshalb keinen
    Converter (``SaveLoadAdapterLabel`` schreibt den Eintrag als Ganzes).
    """

    ITEM_NAME = "Label"

    def __init__(self, *,
                 id: str,
                 name: str,
                 icon: str | None,
                 color: str | None,
                 description: str | None,
                 managed_kind: EnumManagedLabelKind | None,
                 managed_target_id: str | None,
                 created: bool) -> None:
        super().__init__(id=id)
        self._add_member(_KEY.NAME,
                         name)
        self._add_member(_KEY.ICON,
                         icon)
        self._add_member(_KEY.COLOR,
                         color)
        self._add_member(_KEY.DESCRIPTION,
                         description)
        self._add_member(_KEY.MANAGED_KIND,
                         managed_kind)
        self._add_member(_KEY.MANAGED_TARGET_ID,
                         managed_target_id)
        self._add_member(_KEY.CREATED,
                         created)

    @property
    def is_managed(self) -> bool:
        """Der Device Manager pflegt das Label (Person, Kategorie, Unterbereich)."""
        return self.get(_KEY.MANAGED_KIND) is not None

    @property
    def has_own_description(self) -> bool:
        """Die Beschreibung stammt von uns (beginnt mit „Device Manager:“); nur solche überschreibt ``SyncLabel``."""
        description = self.get(_KEY.DESCRIPTION)
        return description is not None and description.startswith(DESCRIPTION_MARK)

    def rename(self, name: str) -> None:
        """Neuer Name nach ``checked_name()``; Eindeutigkeit prüfen ``ServiceLabel`` und ``SyncLabel``."""
        self._member(_KEY.NAME).set(checked_name(name))

    def manage(self,
               kind: EnumManagedLabelKind,
               target_id: str,
               created: bool) -> None:
        """Ab jetzt gepflegt; ``created`` = wir haben es angelegt (sonst übernommen)."""
        self._member(_KEY.MANAGED_KIND).set(kind)
        self._member(_KEY.MANAGED_TARGET_ID).set(target_id)
        self._member(_KEY.CREATED).set(created)

    def release(self) -> None:
        """Wieder ein normales Label; die Beschreibung entfernt ``SyncLabel``."""
        self._member(_KEY.MANAGED_KIND).set(None)
        self._member(_KEY.MANAGED_TARGET_ID).set(None)
        self._member(_KEY.CREATED).set(False)
