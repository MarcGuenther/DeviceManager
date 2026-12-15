"""Basis aller SaveLoadAdapter (Class Scheme.md, 1.9, 3.1).
Lädt und speichert eine Art von Item (C#: ``SaveLoadAdapter<T> where T : Item``).
Bekommt seine Quellen per Konstruktor (Injection), hält keine Daten von
Items. Laden und Speichern sind Schablonenmethoden: ``load()``,
``load_all()`` und ``save()`` stehen nur hier, die Ableitung setzt
``_read()``, ``_read_all()``, ``_write()`` und ``exists()`` um.
"""

import logging
from abc import ABC, abstractmethod
from typing import Any, ClassVar, Final, get_args

from ..error import ErrorSource
from ..item import EnumMemberSource, Item

_LOGGER: Final = logging.getLogger(__name__)


class SaveLoadAdapter[T: Item](ABC):
    """Basis aller SaveLoadAdapter (Class Scheme.md, 1.9, 3.1)."""

    # member
    # region
    _item_class: ClassVar[type[Item]]
    """Gespeicherte Item-Klasse; liest ``__init_subclass__`` aus dem Typparameter (wie ``typeof(T)`` in C#)."""
    # endregion

    # getter
    # region
    @property
    def _item_name(self) -> str:
        """``ITEM_NAME`` der gespeicherten Item-Klasse, für Meldungen („Gerät … gibt es nicht“)."""
        return self._item_class.ITEM_NAME
    # endregion

    # methods
    # region
    def __init_subclass__(cls, **kwargs: Any) -> None:
        """Nimmt die Item-Klasse aus ``SaveLoadAdapter[ItemDevice]``; offene Typparameter zählen nicht."""
        super().__init_subclass__(**kwargs)
        for base in getattr(cls, "__orig_bases__", ()):
            for arg in get_args(base):
                if isinstance(arg, type) and issubclass(arg, Item):
                    cls._item_class = arg
                    return

    def load(self, id: str) -> T:
        """Item erzeugen und befüllen; fehlt es, wirft ``_read()`` ``ErrorNotFound``."""
        try:
            return self._read(id)
        except TypeError as err:
            raise self._data_invalid(err) from err

    def load_many(self, ids: list[str]) -> list[T]:
        """Mehrere Items, ``load()`` je ID."""
        return [self.load(id) for id in ids]

    def load_all(self) -> list[T]:
        """Alle Items dieser Art."""
        try:
            return self._read_all()
        except TypeError as err:
            raise self._data_invalid(err) from err

    @abstractmethod
    def exists(self, id: str) -> bool:
        """Gibt es das Item? Für Prüfungen ohne Laden."""

    def save(self, item: T) -> None:
        """Geänderte Member in ihre Quellen schreiben, danach bestätigen.
        Wirft ``_write()``, bleiben die Änderungen offen.
        """
        if _LOGGER.isEnabledFor(logging.DEBUG):
            changed = [f"{key.name}={value!r}" for source in EnumMemberSource
                       for key, value in item.changes(source).items()]
            if changed:
                _LOGGER.debug("Speichern %s %s: %s", type(item).__name__, item.id, ", ".join(changed))
        self._write(item)
        item.accept_changes()

    @abstractmethod
    def _read(self, id: str) -> T:
        """Item aus den Quellen erzeugen; fehlt es, ``ErrorNotFound``."""

    @abstractmethod
    def _read_all(self) -> list[T]:
        """Alle Items aus den Quellen erzeugen."""

    @abstractmethod
    def _write(self, item: T) -> None:
        """Geänderte Member je Quelle schreiben; Fehler der Quelle in ``ErrorSource`` übersetzen."""

    @staticmethod
    def _data_invalid(err: TypeError) -> ErrorSource:
        """Falscher Typ in der Quelle → ``data_invalid``."""
        return ErrorSource(code="data_invalid", message=f"Ungültige Daten in der Quelle: {err}")
    # endregion
