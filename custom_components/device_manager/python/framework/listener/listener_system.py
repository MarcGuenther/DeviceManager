"""Eingang für alles ohne Item: Start von HA und täglicher Zeitgeber.
Startet als einziger Listener direkt; die übrigen startet er, sobald HA fertig ist.
Das Framework kennt hier weder HA noch die Items. Jeder Aufruf läuft im Rahmen seines
Services und damit mit allen Syncs: Der erste ist der volle Abgleich nach dem Start.
Events vor dem Start hört niemand; was bis dahin geschah, holt dieser Abgleich nach.
"""

from collections.abc import Awaitable, Callable, Coroutine
from typing import Any, Final, override

from .listener import Listener

type Listen = Callable[[Callable[[], None]], Callable[[], None]]
"""Meldet einen Rückruf bei HA an und liefert die Abmelde-Funktion."""


class ListenerSystem(Listener):
    """Eingang für alles ohne Item: Start von HA und täglicher Zeitgeber."""

    # new
    # region
    def __init__(self, *,
                 create_task: Callable[[Coroutine[Any, Any, None]], object],
                 listen_started: Listen,
                 listen_daily: Listen,
                 started: tuple[Callable[[], Awaitable[None]], ...],
                 maintenance: tuple[Callable[[], Awaitable[None]], ...],
                 listeners: tuple[Listener, ...]) -> None:
        """``listen_started`` meldet einmalig, dass HA fertig gestartet ist (bei laufendem HA sofort), ``listen_daily``
        meldet täglich. ``started`` läuft einmal nach dem Start (Soll gegen Ist), ``maintenance`` nach dem
        Start und dann täglich (abgelaufene Daten entfernen). ``listeners`` sind die übrigen Listener.
        """
        super().__init__(create_task=create_task)
        self._listen_started: Final[Listen] = listen_started
        self._listen_daily: Final[Listen] = listen_daily
        self._started: Final[tuple[Callable[[], Awaitable[None]], ...]] = started
        self._maintenance: Final[tuple[Callable[[], Awaitable[None]], ...]] = maintenance
        self._listeners: Final[tuple[Listener, ...]] = listeners
    # endregion

    # methods
    # region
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
        """Erst Listener, dann Soll gegen Ist und Abgleich: Events währenddessen warten auf den Lock."""
        for listener in self._listeners:
            listener.start()
        for call in self._started:
            self._call(call)
        self._on_daily()

    def _on_daily(self) -> None:
        """Abgelaufene Daten entfernen, nebenbei alles abgleichen.
        Jeder Aufruf ist ein eigener Task, ein Fehler hält die übrigen nicht auf.
        """
        for call in self._maintenance:
            self._call(call)
    # endregion
