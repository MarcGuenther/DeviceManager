"""Freien Namen mit Zähler finden (allgemeiner Baustein)."""

from collections.abc import Iterable


def unique_name(name: str,
                taken: Iterable[str]) -> str:
    """``name``, falls frei, sonst ``name (2)``, ``name (3)`` …; Groß-/Kleinschreibung zählt nicht.

    ``taken`` sind die Namen der anderen Items; beim Umbenennen gehört der
    eigene Name nicht dazu.
    """
    used = {other.casefold() for other in taken}
    candidate = name
    number = 2
    while candidate.casefold() in used:
        candidate = f"{name} ({number})"
        number += 1
    return candidate
