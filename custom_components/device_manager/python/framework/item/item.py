"""Abstrakte Basisklasse aller Items.
Member liegen im Dictionary ``_members``, Zugriff über typisierte Schlüssel.
Lesen von außen mit ``get(key)``, Ändern ohne Regeln mit ``set(key, value)``,
Ändern mit Regeln über fachliche Methoden der Ableitung.
"""

from abc import ABC
from typing import ClassVar, Final, cast

from ..converter.converter_json import ConverterJson
from ..converter.json_value_type import JsonValueType
from .enum_member_source import EnumMemberSource
from .member import Member
from .member_key import MemberKey
from .member_key_settable import MemberKeySettable


class Item(ABC):  # noqa: B024 – abstrakt ohne abstrakte Methode, nur Ableitungen werden erzeugt
    """Abstrakte Basisklasse aller Items."""

    # member
    # region
    ITEM_NAME: ClassVar[str]
    """Deutscher Name der Art von Item für Meldungen („Gerät“); jedes konkrete Item setzt ihn."""
    # endregion

    # new
    # region
    def __init__(self, *, id: str) -> None:
        """``id`` ist fest und unterscheidet das Item von allen anderen seiner Klasse."""
        self.id: Final[str] = id
        self._members: Final[dict[MemberKey[object], Member[object]]] = {}
    # endregion

    # methods
    # region
    def __eq__(self, other: object) -> bool:
        """Gleiche Klasse und gleiche ``id`` = dasselbe Item.
        Die Klasse zählt mit, weil z. B. ein älterer Unterbereich dieselbe ID hat wie sein HA-Bereich.
        """
        if not isinstance(other, Item): return NotImplemented
        return type(self) is type(other) and self.id == other.id

    def __hash__(self) -> int:
        return hash((type(self), self.id))

    def get[T](self, key: MemberKey[T]) -> T:
        """Wert eines Members, nie das Member-Objekt."""
        return self._member(key).value

    def changes(self, source: EnumMemberSource) -> dict[MemberKey[object], object]:
        """Geänderte Member einer Quelle mit ihrem neuen Wert."""
        return {key: member.value for key, member in self._members.items() if key.source is source and member.changed}

    def changes_json(self, source: EnumMemberSource) -> dict[str, JsonValueType]:
        """Geänderte Member einer Quelle als JSON, Schlüssel ``key.name``."""
        return {key.name: member.json for key, member in self._members.items()
                if key.source is source and member.changed}

    def set[T](self, key: MemberKeySettable[T], value: T) -> None:
        """Ändern ohne Regeln; nur mit ``MemberKeySettable``. Nie überschreiben."""
        self._member(key).set(value)

    def accept_changes(self) -> None:
        """Aktuelle Werte werden Startwerte; erst nach erfolgreichem Speichern."""
        for member in self._members.values():
            member.accept()

    def _add_member[T](self, key: MemberKey[T], start: T, converter: ConverterJson[T] | None = None) -> Member[T]:
        """Member mit Startwert anlegen; ``converter`` nur für Member, die in unsere Datei gehen."""
        if key in self._members:
            raise RuntimeError(f"Member {key.name} ist bereits angelegt")
        member = Member(start=start, converter=converter)
        # Member[T] ist invariant; der Schlüssel garantiert den Typ (siehe _member).
        self._members[key] = cast(Member[object], member)
        return member

    def _member[T](self, key: MemberKey[T]) -> Member[T]:
        """Member mit vollem Typ, zum Ändern mit Regeln."""
        return cast(Member[T], self._members[key])
    # endregion
