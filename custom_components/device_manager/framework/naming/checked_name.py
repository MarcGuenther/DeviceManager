"""Namen prüfen (allgemeiner Baustein)."""

from typing import Final

from ..error import ErrorRule

NAME_MAX_LENGTH: Final = 50


def checked_name(name: str) -> str:
    """Name ohne Leerraum am Rand; nicht leer, höchstens ``NAME_MAX_LENGTH`` Zeichen.

    Eine Funktion statt einer Methode, weil manche Namen geprüft werden,
    bevor es das Item gibt (z. B. ``SaveLoadAdapterFloor.create()``, wo HA
    die ID erst vergibt). C#: statische Hilfsmethode.
    """
    name = name.strip()
    if not name:
        raise ErrorRule(code="name_empty",
                        message="Der Name darf nicht leer sein")
    if len(name) > NAME_MAX_LENGTH:
        raise ErrorRule(code="name_too_long",
                        message=f"Der Name darf höchstens {NAME_MAX_LENGTH} Zeichen haben")
    return name
