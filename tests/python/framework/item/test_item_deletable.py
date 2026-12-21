"""Tests für ItemDeletable (Class Scheme.md, 3.4)."""

from datetime import UTC, datetime, timedelta

from custom_components.device_manager.python.framework.item import EnumMemberSource, ItemDeletable

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)
KEEP = timedelta(days=ItemDeletable.DELETED_KEEP_DAYS)


class ItemDeletableTest(ItemDeletable):
    """Kleinste Ableitung; ``ItemDeletable`` selbst wird nie erzeugt."""


def _item(*,
          exists: bool = False,
          deleted_at: datetime | None = None) -> ItemDeletableTest:
    return ItemDeletableTest(id="x", exists=exists, deleted_at=deleted_at)


def test_exists() -> None:
    assert _item(exists=True).exists
    assert not _item().exists


def test_is_expired_after_keep_days() -> None:
    assert not _item().is_expired(NOW)
    item = _item(deleted_at=NOW)
    assert not item.is_expired(NOW + KEEP - timedelta(seconds=1))
    assert item.is_expired(NOW + KEEP)


def test_mark_deleted_keeps_first_time() -> None:
    item = _item()
    assert item.mark_deleted(NOW)
    assert not item.mark_deleted(NOW + timedelta(days=1))
    assert item.get(ItemDeletable.DELETED_AT) == NOW
    assert item.changes_json(EnumMemberSource.DM) == {"deleted_at": NOW.isoformat()}


def test_restore_only_when_marked() -> None:
    assert not _item().restore()
    item = _item(deleted_at=NOW)
    assert item.restore()
    assert item.get(ItemDeletable.DELETED_AT) is None
