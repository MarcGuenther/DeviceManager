"""Rang eines vergebenen Namens unter gleichen Namen (allgemeiner Baustein)."""

import sys


def name_rank(name: str | None, base_name: str) -> int:
    """Rang von ``name`` unter den Namen zu ``base_name``: ``Dach`` hat 1, ``Dach 2`` hat 2 usw.
    Groß-/Kleinschreibung zählt nicht. ``None`` und Namen, die nicht zu ``base_name`` gehören, kommen zuletzt.
    Wer nach dem Rang sortiert, bevor er Ziffern vergibt, lässt dem ersten
    seinen Namen (E27).
    """
    if name is None: return sys.maxsize
    if name.casefold() == base_name.casefold(): return 1
    prefix, _, digits = name.rpartition(" ")
    is_counted: bool = prefix.casefold() == base_name.casefold() and digits.isdecimal() and not digits.startswith("0")
    return int(digits) if is_counted and int(digits) > 1 else sys.maxsize
