"""Lädt Personen aus HA und unsere Daten aus der Datei (Class Scheme.md, 2.7, 3.1)."""

from collections.abc import Callable
from typing import Final, override

from ...framework.converter import CONVERTER_JSON_STR_NULLABLE
from ...framework.error import ErrorNotFound
from ...framework.ha import State, StateMachine
from ...framework.item import EnumMemberSource
from ...framework.save_load_adapter import SaveLoadAdapter
from ...framework.source import EnumSourceFileSection, SourceFile
from .item_person import ItemPerson
from .item_person__member_key import PersonMemberKey

_DOMAIN: Final = "person"
_SECTION: Final = EnumSourceFileSection.PERSONS
_KEY: Final = PersonMemberKey


class SaveLoadAdapterPerson(SaveLoadAdapter[ItemPerson]):
    """Quellen: die Entitäten ``person.*`` in HA (nur lesend) und Abschnitt ``persons``.

    Ein Eintrag in unserer Datei gibt es nur mit Farbe oder eigenem Icon;
    fehlt er, sind beide ``None``.
    """

    def __init__(self, *,
                 states: StateMachine,
                 is_started: Callable[[], bool],
                 source_file: SourceFile) -> None:
        self._states: Final[StateMachine] = states
        self._is_started: Final[Callable[[], bool]] = is_started
        self._source_file: Final[SourceFile] = source_file

    @property
    def ready(self) -> bool:
        """HA ist fertig gestartet; vorher fehlen Personen eventuell noch."""
        return self._is_started()

    @override
    def exists(self, id: str) -> bool:
        return id in self._persons()

    def load_or_new(self, person_id: str) -> ItemPerson:
        """Wie ``load``; zeigt HA die Person noch nicht (gerade angelegt), Name = ID, ohne Bild und HA-Icon."""
        state = self._persons().get(person_id)
        if state is not None:
            return self._from_state(person_id,
                                    state)
        return self._from_values(person_id,
                                 name=person_id,
                                 picture=None,
                                 icon=None)

    def stored_ids(self) -> list[str]:
        """IDs aller Einträge in unserer Datei, auch solcher ohne Person in HA."""
        return list(self._source_file.section(_SECTION))

    def discard(self, person_id: str) -> None:
        """Unseren Eintrag endgültig entfernen (Person in HA gelöscht, es gibt kein Item mehr)."""
        self._source_file.remove_entry(_SECTION,
                                       person_id)

    @override
    def _read(self, id: str) -> ItemPerson:
        state = self._persons().get(id)
        if state is None:
            raise ErrorNotFound(code="not_found",
                                message=f"Person {id} gibt es nicht")
        return self._from_state(id,
                                state)

    @override
    def _read_all(self) -> list[ItemPerson]:
        return [self._from_state(id, state)
                for id, state in self._persons().items()]

    @override
    def _write(self, item: ItemPerson) -> None:
        """Ein Eintrag nur mit Farbe oder eigenem Icon; sind beide leer, verschwindet er."""
        values = item.changes_json(EnumMemberSource.DM)
        if not values:
            return
        if item.get(_KEY.COLOR) is None and item.get(_KEY.OWN_ICON) is None:
            self._source_file.remove_entry(_SECTION,
                                           item.id)
        else:
            self._source_file.set_values(_SECTION,
                                         item.id,
                                         values)

    def _persons(self) -> dict[str, State]:
        """ID → Zustand; die ID ist das Attribut ``id``, sonst die Entitäts-ID (wie heute)."""
        return {str(state.attributes.get("id") or state.entity_id): state
                for state in self._states.async_all(_DOMAIN)}

    def _from_state(self,
                    id: str,
                    state: State) -> ItemPerson:
        attributes = state.attributes
        return self._from_values(id,
                                 name=str(attributes.get("friendly_name") or state.entity_id),
                                 picture=_str_or_none(attributes.get("entity_picture")),
                                 icon=_str_or_none(attributes.get("icon")))

    def _from_values(self,
                     id: str,
                     *,
                     name: str,
                     picture: str | None,
                     icon: str | None) -> ItemPerson:
        """HA-Werte wie übergeben, Farbe und eigenes Icon aus unserer Datei."""
        entry = self._source_file.entry(_SECTION, id) or {}
        return ItemPerson(id=id,
                          name=name,
                          picture=picture,
                          icon=icon,
                          color=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.COLOR.name)),
                          own_icon=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.OWN_ICON.name)))


def _str_or_none(value: object) -> str | None:
    """HA-Attribute sind ungeprüft; nur nicht leere Strings gelten."""
    return value if isinstance(value, str) and value else None
