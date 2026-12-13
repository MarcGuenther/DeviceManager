"""Eingang für alles ohne Item: Start von HA und täglicher Zeitgeber (Class Scheme.md, 3.11)."""

from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, Final, override

from .listener import Listener

type Listen = Callable[[Callable[[], None]], Callable[[], None]]
"""Meldet einen Rückruf bei HA an und liefert die Abmelde-Funktion."""


class ListenerSystem(Listener):
    """Startet als einziger Listener direkt; die übrigen startet es, sobald HA fertig ist.

    ``listen_started`` (in HA ``async_at_started``, bei laufendem HA sofort)
    und ``listen_daily`` (täglicher Zeitgeber) kommen per Injection, ebenso
    die Wartungsaufrufe ``maintenance`` (``purge_expired`` von Gerät und
    Entität). So kennt das Framework weder HA noch die Items. Jeder
    Wartungsaufruf läuft im Rahmen seines Services und damit mit allen Syncs:
    Der erste ist der volle Abgleich nach dem Start.
    """

    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 listen_started: Listen,
                 listen_daily: Listen,
                 maintenance: tuple[Callable[[], Awaitable[None]], ...],
                 listeners: tuple[Listener, ...]) -> None:
        super().__init__(create_task=create_task)
        self._listen_started: Final[Listen] = listen_started
        self._listen_daily: Final[Listen] = listen_daily
        self._maintenance: Final[tuple[Callable[[], Awaitable[None]], ...]] = maintenance
        self._listeners: Final[tuple[Listener, ...]] = listeners

    @override
    def start(self) -> None:
        self._unsubscribes.append(self._listen_started(self._on_started))
        self._unsubscribes.append(self._listen_daily(self._on_daily))

    @override
    def stop(self) -> None:
        """Erst die übrigen Listener abmelden, dann sich selbst."""
        for listener in self._listeners:
            listener.stop()
        super().stop()

    def _on_started(self) -> None:
        """Erst Listener, dann Abgleich: Events währenddessen warten auf den Lock."""
        for listener in self._listeners:
            listener.start()
        self._on_daily()

    def _on_daily(self) -> None:
        """Abgelaufene Daten entfernen, nebenbei alles abgleichen."""
        for call in self._maintenance:
            self._call(call)
