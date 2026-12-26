"""Lädt und speichert Labels in HAs LabelRegistry und Abschnitt ``managed_labels``.
Quellen: HAs LabelRegistry (lesen und schreiben) und Abschnitt ``managed_labels``.
Einen Eintrag in unserer Datei gibt es nur für gepflegte Labels, mit allen
drei DM-Membern; fehlt er, ist das Label normal. Lehnt HA ab
(``ValueError``, z. B. Name vergeben), wird daraus
``ErrorSource("ha_rejected")``.
"""

from typing import Final, override

from ...framework.converter import CONVERTER_JSON_BOOL, CONVERTER_JSON_STR, JsonValueType
from ...framework.error import ErrorNotFound, ErrorSource
from ...framework.ha import LabelEntry, LabelRegistry
from ...framework.item import EnumMemberSource
from ...framework.naming import checked_name
from ...framework.save_load_adapter import SaveLoadAdapter
from ...framework.source import EnumSourceFileSection, SourceFile
from .item_label import ItemLabel
from .item_label__enum_managed_label_kind import CONVERTER_JSON_ENUM_MANAGED_LABEL_KIND, EnumManagedLabelKind
from .item_label__member_key import LabelMemberKey


class SaveLoadAdapterLabel(SaveLoadAdapter[ItemLabel]):
    """Lädt und speichert Labels in HAs LabelRegistry und Abschnitt ``managed_labels``."""

    # member
    # region
    _SECTION: Final = EnumSourceFileSection.MANAGED_LABELS
    # endregion

    # new
    # region
    def __init__(self, *, label_registry: LabelRegistry, source_file: SourceFile) -> None:
        """``label_registry`` ist die Quelle aller Labels, ``source_file`` kennt dazu die gepflegten."""
        self._label_registry: Final[LabelRegistry] = label_registry
        self._source_file: Final[SourceFile] = source_file
    # endregion

    # methods
    # region
    @override
    def exists(self, id: str) -> bool:
        return self._label_registry.async_get_label(id) is not None

    def load_managed(self) -> list[ItemLabel]:
        """Alle gepflegten Labels, die es in HA gibt."""
        return [label for label in self.load_all() if label.is_managed]

    def stored_ids(self) -> list[str]:
        """IDs aller Einträge in unserer Datei, auch solcher ohne Label in HA."""
        return list(self._source_file.section(self._SECTION))

    def stored_target(self, label_id: str) -> tuple[EnumManagedLabelKind, str] | None:
        """Art und Ziel aus unserem Eintrag, auch wenn das Label in HA fehlt; ``None`` ohne Eintrag."""
        stored = self._source_file.entry(self._SECTION, label_id)
        if stored is None: return None
        try:
            return (CONVERTER_JSON_ENUM_MANAGED_LABEL_KIND.from_json(stored.get(LabelMemberKey.MANAGED_KIND.name)),
                    CONVERTER_JSON_STR.from_json(stored.get(LabelMemberKey.MANAGED_TARGET_ID.name)))
        except TypeError as err:
            raise self._data_invalid(err) from err

    def create(self, *, name: str, icon: str | None, color: str | None, description: str | None) -> ItemLabel:
        """Neues normales Label in HA; Name nach ``checked_name()``, HA vergibt die ID.
        Ein alter Eintrag mit derselben ID (Label in HA gelöscht, ID neu
        vergeben) wird entfernt.
        """
        name = checked_name(name)
        try:
            entry = self._label_registry.async_create(name, color=color, icon=icon, description=description)
        except ValueError as err:
            raise _ha_rejected(name, err) from err
        self.discard(entry.label_id)
        return self._from_entry(entry)

    def remove(self, label: ItemLabel) -> None:
        """Label in HA löschen (HA nimmt es von allen Geräten) und unseren Eintrag entfernen."""
        self._label_registry.async_delete(label.id)
        self.discard(label.id)

    def discard(self, label_id: str) -> None:
        """Nur unseren Eintrag entfernen (Label in HA schon gelöscht, es gibt kein Item mehr)."""
        self._source_file.remove_entry(self._SECTION, label_id)

    @override
    def _read(self, id: str) -> ItemLabel:
        entry = self._label_registry.async_get_label(id)
        if entry is None:
            raise ErrorNotFound(code="not_found", message=f"Label {id} gibt es nicht")
        return self._from_entry(entry)

    @override
    def _read_all(self) -> list[ItemLabel]:
        return [self._from_entry(entry) for entry in self._label_registry.async_list_labels()]

    @override
    def _write(self, item: ItemLabel) -> None:
        """HA: bei einer Änderung alle vier Werte; Datei: Eintrag ganz schreiben oder entfernen."""
        if item.changes(EnumMemberSource.HA):
            try:
                self._label_registry.async_update(item.id,
                                                  name=item.get(LabelMemberKey.NAME),
                                                  icon=item.get(LabelMemberKey.ICON),
                                                  color=item.get(LabelMemberKey.COLOR),
                                                  description=item.get(LabelMemberKey.DESCRIPTION))
            except ValueError as err:
                raise _ha_rejected(item.get(LabelMemberKey.NAME), err) from err
        if not item.changes(EnumMemberSource.DM): return
        if item.is_managed:
            self._source_file.set_values(self._SECTION, item.id, _managed_json(item))
        else:
            self.discard(item.id)

    def _from_entry(self, entry: LabelEntry) -> ItemLabel:
        """HA-Werte aus dem Eintrag, DM-Werte aus unserer Datei (fehlt er: normales Label)."""
        stored = self._source_file.entry(self._SECTION, entry.label_id)
        if stored is None: return _item(entry)
        managed_kind = CONVERTER_JSON_ENUM_MANAGED_LABEL_KIND.from_json(stored.get(LabelMemberKey.MANAGED_KIND.name))
        managed_target_id = CONVERTER_JSON_STR.from_json(stored.get(LabelMemberKey.MANAGED_TARGET_ID.name))
        created = CONVERTER_JSON_BOOL.from_json(stored.get(LabelMemberKey.CREATED.name))
        return _item(entry, managed_kind=managed_kind, managed_target_id=managed_target_id, created=created)
    # endregion


def _item(entry: LabelEntry,
          *,
          managed_kind: EnumManagedLabelKind | None = None,
          managed_target_id: str | None = None,
          created: bool = False) -> ItemLabel:
    """Label aus dem HA-Eintrag; ohne weitere Angaben ein normales."""
    return ItemLabel(id=entry.label_id,
                     name=entry.name,
                     icon=entry.icon,
                     color=entry.color,
                     description=entry.description,
                     managed_kind=managed_kind,
                     managed_target_id=managed_target_id,
                     created=created)


def _managed_json(item: ItemLabel) -> dict[str, JsonValueType]:
    """Alle drei DM-Member; nur für gepflegte Labels."""
    kind = item.get(LabelMemberKey.MANAGED_KIND)
    target_id = item.get(LabelMemberKey.MANAGED_TARGET_ID)
    if kind is None or target_id is None:
        raise RuntimeError(f"Label {item.id} ist nicht gepflegt")
    return {LabelMemberKey.MANAGED_KIND.name: CONVERTER_JSON_ENUM_MANAGED_LABEL_KIND.to_json(kind),
            LabelMemberKey.MANAGED_TARGET_ID.name: CONVERTER_JSON_STR.to_json(target_id),
            LabelMemberKey.CREATED.name: CONVERTER_JSON_BOOL.to_json(item.get(LabelMemberKey.CREATED))}


def _ha_rejected(name: str, err: ValueError) -> ErrorSource:
    """``name`` nennt in der Meldung das Label."""
    return ErrorSource(code="ha_rejected", message=f"HA lehnt das Label „{name}“ ab: {err}")
