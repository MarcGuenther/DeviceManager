"""Namen vergeben, die der Device Manager in HA anlegt (Bereiche, Labels).

Regeln bei Namenskonflikten: Der erste behält seinen Namen, weitere bekommen
„ 2“, „ 3“ … Fremde Bereiche und Labels blockieren den Namen nur. Bei
verwalteten Namen bleiben die Zähler lückenlos: Löst sich ein Konflikt auf,
rücken die anderen nach.
"""

from __future__ import annotations

import logging
import re
from collections.abc import Callable, Iterable
from typing import Any

from .const import SUB_AREA_SEPARATOR

_LOGGER = logging.getLogger(__name__)

# „Passt nicht“ beim Sortieren nach Zählern (kommt ans Ende)
_NO_COUNTER = 10**6


def normalize(name: str) -> str:
    """Namen so vergleichen wie HA (Groß-/Kleinschreibung und Leerzeichen egal)."""
    return name.casefold().replace(" ", "")


def with_counter(base: str, number: int) -> str:
    """„Bett links“, „Bett links 2“, „Bett links 3“ …"""
    return base if number <= 1 else f"{base} {number}"


def counter_of(name: str | None, base: str) -> int:
    """Welche Nummer trägt `name` bezogen auf `base`? 1 = ohne Zahl, sehr groß = passt nicht."""
    if not name:
        return _NO_COUNTER
    match = re.fullmatch(re.escape(base) + r"(?: (\d+))?", name, flags=re.IGNORECASE)
    if not match:
        return _NO_COUNTER
    return int(match.group(1)) if match.group(1) else 1


def first_free_name(base: str, taken: set[str]) -> str:
    """Erster freier Name: base, base 2, base 3 … (`taken` = normalisierte Namen)."""
    number = 1
    while normalize(with_counter(base, number)) in taken:
        number += 1
    return with_counter(base, number)


def assign_names(
    items: Iterable[tuple[str, str, str | None]], reserved: set[str]
) -> dict[str, str]:
    """Namen mit lückenlosen Zählern vergeben.

    items: (Schlüssel, Grundname, aktueller Name oder None)
    reserved: normalisierte Namen, die fremde Objekte belegen (wird ergänzt)
    Innerhalb gleicher Grundnamen bleibt die bisherige Reihenfolge erhalten
    (kleinste Nummer zuerst); wer neu dazukommt, kommt ans Ende.
    """
    groups: dict[str, list[tuple[str, str, str | None]]] = {}
    for item in items:
        groups.setdefault(normalize(item[1]), []).append(item)
    result: dict[str, str] = {}
    for group in groups.values():
        group.sort(key=lambda it: (counter_of(it[2], it[1]), it[0]))
        number = 1
        for key, base, _current in group:
            while normalize(with_counter(base, number)) in reserved:
                number += 1
            name = with_counter(base, number)
            result[key] = name
            reserved.add(normalize(name))
            number += 1
    return result


def rename_two_phase(
    targets: dict[str, str],
    get_name: Callable[[str], str],
    rename: Callable[[str, str], Any],
) -> None:
    """Umbenennen ohne Zwischenkonflikte: erst auf eindeutige Zwischennamen,
    dann auf die Zielnamen (z. B. „X 2“ → „X“, während „X“ → „Y“ wird)."""
    todo = {oid: name for oid, name in targets.items() if get_name(oid) != name}
    for oid in todo:
        rename(oid, f"~dm~{oid}")
    for oid, name in todo.items():
        try:
            rename(oid, name)
        except ValueError:
            _LOGGER.warning("Device Manager: Name „%s“ ist belegt", name)


def sub_area_name(parent_name: str, short_name: str) -> str:
    """„Schlafzimmer · Bett links“."""
    return f"{parent_name}{SUB_AREA_SEPARATOR}{short_name}"
