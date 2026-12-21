"""Tests für TimestampHistory und ConflictGuard (Class Scheme.md, 3.14)."""

from custom_components.device_manager.python.framework.conflict_guard import ConflictGuard
from custom_components.device_manager.python.framework.timestamp_history import TimestampHistory


def test_history_exceeds_limit_only_within_window() -> None:
    history = TimestampHistory(limit=2,
                               window_seconds=10)
    history.register(0)
    history.register(5)
    assert not history.limit_exceeded
    history.register(9)
    assert history.limit_exceeded


def test_history_drops_old_timestamps() -> None:
    history = TimestampHistory(limit=2,
                               window_seconds=10)
    history.register(0)
    history.register(5)
    history.register(16)
    assert not history.limit_exceeded


def test_history_clear() -> None:
    history = TimestampHistory(limit=0,
                               window_seconds=10)
    history.register(0)
    history.clear()
    assert not history.limit_exceeded


def test_guard_gives_up_after_limit_and_stays_given_up() -> None:
    guard = ConflictGuard(limit=2,
                          window_seconds=30)
    assert guard.register("device:a")
    assert guard.register("device:a")
    assert not guard.register("device:a")
    assert not guard.register("device:a")
    assert guard.is_given_up("device:a")
    assert guard.given_up == frozenset({"device:a"})


def test_guard_keeps_targets_apart() -> None:
    guard = ConflictGuard(limit=1,
                          window_seconds=30)
    guard.register("device:a")
    guard.register("device:a")
    assert guard.register("entity:a")
    assert not guard.is_given_up("entity:a")


def test_guard_clear_forgets_given_up() -> None:
    guard = ConflictGuard(limit=0,
                          window_seconds=30)
    guard.register("device:a")
    guard.clear()
    assert not guard.is_given_up("device:a")
    assert guard.register("device:b") is False
