"""Test für das Protocol Notifier (Class Scheme.md, 3.13)."""

from custom_components.device_manager.python.framework.notifier import Notifier


class NotifierTest:
    """Test-Notifier: merkt sich die offenen Nachrichten je ID."""

    def __init__(self) -> None:
        self.open: dict[str, tuple[str, str]] = {}

    def notify(self,
               notification_id: str,
               title: str,
               message: str) -> None:
        self.open[notification_id] = (title, message)

    def dismiss(self, notification_id: str) -> None:
        self.open.pop(notification_id, None)


def test_test_notifier_fulfills_protocol() -> None:
    test_notifier = NotifierTest()
    notifier: Notifier = test_notifier
    notifier.notify("device_manager_conflict_device:a", "Konflikt", "erste")
    notifier.notify("device_manager_conflict_device:a", "Konflikt", "zweite")
    assert test_notifier.open == {"device_manager_conflict_device:a": ("Konflikt", "zweite")}
    notifier.dismiss("device_manager_conflict_device:a")
    assert not test_notifier.open
