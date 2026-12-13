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

    def purge(self, person: ItemPerson) -> None:
        """Unseren Eintrag endgültig entfernen (Person in HA gelöscht)."""
        self._source_file.remove_entry(_SECTION,
                                       person.id)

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
        values = item.changes_json(EnumMemberSource.DM)
        if values:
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
        entry = self._source_file.entry(_SECTION, id) or {}
        attributes = state.attributes
        return ItemPerson(id=id,
                          name=str(attributes.get("friendly_name") or state.entity_id),
                          picture=_str_or_none(attributes.get("entity_picture")),
                          icon=_str_or_none(attributes.get("icon")),
                          color=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.COLOR.name)),
                          own_icon=CONVERTER_JSON_STR_NULLABLE.from_json(entry.get(_KEY.OWN_ICON.name)))


def _str_or_none(value: object) -> str | None:
    """HA-Attribute sind ungeprüft; nur nicht leere Strings gelten."""
    return value if isinstance(value, str) and value else None
