"""Typisierter Schlüssel eines Members (Class Scheme.md, 3.4)."""

from dataclasses import dataclass

from .enum_member_source import EnumMemberSource


@dataclass(frozen=True, kw_only=True)
class MemberKey[T]:
    """Beschreibt einen Member: Quelle, Name und Typ.

    Unveränderlich und deshalb als Schlüssel im Dictionary geeignet
    (C#: ``record``; WPF: ``DependencyProperty``). Der Typ ``T`` wird nicht
    gespeichert, er existiert nur für mypy.
    """

    source: EnumMemberSource
    name: str
