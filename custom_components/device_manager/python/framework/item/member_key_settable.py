"""Schlüssel eines frei setzbaren Members.
Kennzeichnet einen Member ohne Regeln: nur er nimmt ``Item.set()`` an.
C#: Eigenschaft mit öffentlichem ``set`` statt ``private set``.
Eine einfache Prüfung gehört später in den Schlüssel, nicht in ein
überschriebenes ``set``.
``eq=False``: Gleichheit und gemerkten Hash von ``MemberKey`` erben.
"""

from dataclasses import dataclass

from .member_key import MemberKey


@dataclass(frozen=True, kw_only=True, eq=False)
class MemberKeySettable[T](MemberKey[T]):
    """Schlüssel eines frei setzbaren Members."""
