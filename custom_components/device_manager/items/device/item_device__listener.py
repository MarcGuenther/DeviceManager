"""Hört auf Änderungen an HAs Geräten (Class Scheme.md, 1.12, 2.1.5, 3.11)."""

from collections.abc import Callable, Coroutine
from typing import Any, Final, override

from ...framework.ha import Event, EventBus
from ...framework.listener import Listener
from .item_device__member_key import DeviceMemberKey
from .item_device__service import ServiceDevice

EVENT_DEVICE_REGISTRY_UPDATED: Final = "device_registry_updated"
_INFO_KEYS: Final = {key.name: key for key in DeviceMemberKey.INFOS}


class ListenerDevice(Listener):
    """``remove`` → ``handle_removed``, ``create`` → ``handle_returned``,
    ``update`` mit ``area_id`` → ``handle_area_changed``, mit Info-Schlüsseln → ``handle_info_changed``.

    HA meldet in ``changes`` die alten Werte der geänderten Schlüssel; die
    neuen liest der Service selbst.
    """

    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 bus: EventBus,
                 service_device: ServiceDevice) -> None:
        super().__init__(create_task=create_task)
        self._bus: Final[EventBus] = bus
        self._service_device: Final[ServiceDevice] = service_device

    @override
    def start(self) -> None:
        self._unsubscribes.append(self._bus.async_listen(EVENT_DEVICE_REGISTRY_UPDATED,
                                                         self._on_device_registry_updated))

    def _on_device_registry_updated(self, event: Event) -> None:
        device_id = event.data.get("device_id")
        if not isinstance(device_id, str):
            return
        action = event.data.get("action")
        if action == "remove":
            self._call(lambda: self._service_device.handle_removed(device_id))
        elif action == "create":
            self._call(lambda: self._service_device.handle_returned(device_id))
        elif action == "update":
            changes = event.data.get("changes") or {}
            if DeviceMemberKey.AREA_ID.name in changes:
                self._call(lambda: self._service_device.handle_area_changed(device_id))
            keys = [key for name, key in _INFO_KEYS.items() if name in changes]
            if keys:
                self._call(lambda: self._service_device.handle_info_changed(device_id,
                                                                            keys))
