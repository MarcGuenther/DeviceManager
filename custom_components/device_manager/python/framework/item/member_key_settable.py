"""Schlüssel eines frei setzbaren Members (Class Scheme.md, 3.4).
Kennzeichnet einen Member ohne Regeln: nur er nimmt ``Item.set()`` an.
C#: Eigenschaft mit öffentlichem ``set`` statt ``private set``.
``eq=False``: Gleichheit und gemerkten Hash von ``MemberKey`` erben.
"""

from dataclasses import dataclass

from .member_key import MemberKey


@dataclass(frozen=True, kw_only=True, eq=False)
class MemberKeySettable[T](MemberKey[T]):
    """Schlüssel eines frei setzbaren Members (Class Scheme.md, 3.4)."""
