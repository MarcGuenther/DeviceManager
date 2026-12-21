"""Typisierter Schlüssel eines Members (Class Scheme.md, 3.4).
Beschreibt einen Member: Quelle, Name und Typ.
Unveränderlich und deshalb als Schlüssel im Dictionary geeignet
(C#: ``record``; WPF: ``DependencyProperty``). Der Typ ``T`` wird nicht
gespeichert, er existiert nur für mypy.
Gleich sind zwei Schlüssel mit gleicher Quelle und gleichem Namen. Der
Hash wird einmal beim Anlegen berechnet: Jedes Item schlägt seine Member
über den Schlüssel nach, und der Hash eines Enums ist in Python teuer.
Ableitungen geben deshalb ``eq=False`` an, damit ``dataclass`` den Hash
nicht neu erzeugt.
"""

from dataclasses import dataclass, field

from .enum_member_source import EnumMemberSource


@dataclass(frozen=True, kw_only=True)
class MemberKey[T]:
    """Typisierter Schlüssel eines Members (Class Scheme.md, 3.4)."""

    # member
    # region
    source: EnumMemberSource
    name: str
    _hash: int = field(init=False, repr=False, compare=False)
    # endregion

    # methods
    # region
    def __post_init__(self) -> None:
        object.__setattr__(self, "_hash", hash((self.source, self.name)))

    def __hash__(self) -> int:
        return self._hash
    # endregion
