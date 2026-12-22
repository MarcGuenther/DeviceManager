"""Item aus HA, dessen Daten bei uns das Löschen in HA eine Zeit lang überleben."""

from datetime import datetime, timedelta
from typing import Final

from ..converter import CONVERTER_JSON_DATETIME_NULLABLE
from .enum_member_source import EnumMemberSource
from .item import Item
from .member_key import MemberKey


class ItemDeletable(Item):  # noqa: B024 – abstrakt ohne abstrakte Methode, nur Ableitungen werden erzeugt
    """Item aus HA, dessen Daten bei uns das Löschen in HA eine Zeit lang überleben."""

    # member
    # region
    DELETED_KEEP_DAYS: Final = 30
    """So viele Tage bleiben unsere Daten nach dem Löschen in HA erhalten."""
    DELETED_AT: Final = MemberKey[datetime | None](source=EnumMemberSource.DM, name="deleted_at")
    """Zeitpunkt, zu dem wir bemerkt haben, dass der Eintrag in HA fehlt; ``None`` = vorhanden.
    Es gibt nur diesen einen Schlüssel; die Ableitungen verweisen auf dasselbe Objekt.
    """
    # endregion

    # getter
    # region
    @property
    def exists(self) -> bool:
        """[HA] Gibt es den Eintrag gerade in HA?"""
        return self._exists
    # endregion

    # new
    # region
    def __init__(self, *, id: str, exists: bool, deleted_at: datetime | None) -> None:
        """``exists``: Gibt es den Eintrag gerade in HA? Wenn nicht, sind die HA-Member der Ableitung leer.
        ``deleted_at`` ist der Zeitpunkt, zu dem wir das bemerkt haben, sonst ``None``.
        """
        super().__init__(id=id)
        self._exists: Final = exists
        self._add_member(ItemDeletable.DELETED_AT, deleted_at, CONVERTER_JSON_DATETIME_NULLABLE)
    # endregion

    # methods
    # region
    def is_expired(self, now: datetime) -> bool:
        """[DM] Seit ``deleted_at`` sind ``DELETED_KEEP_DAYS`` Tage vergangen."""
        deleted_at = self.get(ItemDeletable.DELETED_AT)
        return deleted_at is not None and now - deleted_at >= timedelta(days=ItemDeletable.DELETED_KEEP_DAYS)

    def mark_deleted(self, now: datetime) -> bool:
        """[DM] Eintrag fehlt in HA; der erste Zeitpunkt bleibt, die Daten bleiben. ``True``, wenn neu markiert."""
        member = self._member(ItemDeletable.DELETED_AT)
        if member.value is not None: return False
        member.set(now)
        return True

    def restore(self) -> bool:
        """[DM] Eintrag ist mit derselben ID wieder in HA. ``True``, wenn er markiert war."""
        member = self._member(ItemDeletable.DELETED_AT)
        if member.value is None: return False
        member.set(None)
        return True
    # endregion
