"""Gleicht die gepflegten Labels in HA an Einstellungen und Zuordnungen an.
Reihenfolge: aufräumen, Ungewünschte weg, Namen, Fehlende anlegen, Aussehen, Geräte.
Aufräumen (Schritt 0): Einträge ohne Label in HA (gelöscht, während der
Device Manager nicht lief) verschwinden still; das Label wird danach neu
angelegt. Übernommene Labels (``CREATED`` falsch) behalten ihren Namen
und werden nie gelöscht, nur freigegeben.
"""

from collections.abc import Callable, Sequence
from typing import Final, override

from ...framework.naming import name_rank, unique_name
from ...framework.sync import Sync
from ..area.item_sub_area__member_key import SubAreaMemberKey
from ..area.item_sub_area__save_load_adapter import SaveLoadAdapterSubArea
from ..category.item_category import ItemCategory
from ..category.item_category__member_key import CategoryMemberKey
from ..category.item_category__save_load_adapter import SaveLoadAdapterCategory
from ..device.item_device import ItemDevice
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from ..person.item_person__member_key import PersonMemberKey
from ..person.item_person__save_load_adapter import SaveLoadAdapterPerson
from ..settings.item_settings__enum_subarea_mode import EnumSubareaMode
from ..settings.item_settings__member_key import SettingsMemberKey
from ..settings.item_settings__save_load_adapter import SaveLoadAdapterSettings
from .item_label import ItemLabel
from .item_label__enum_managed_label_kind import EnumManagedLabelKind
from .item_label__member_key import LabelMemberKey
from .item_label__save_load_adapter import SaveLoadAdapterLabel
from .item_label__wanted import LabelWanted


type _Target = tuple[EnumManagedLabelKind, str]


class SyncLabel(Sync):
    """Gleicht die gepflegten Labels in HA an Einstellungen und Zuordnungen an."""

    # member
    # region
    _TEMP_NAME: Final = "~"
    """Platzhalter, wenn zwei Labels ihre Namen tauschen."""
    _PERSON_ICON: Final = "mdi:account"
    _SUB_AREA_ICON: Final = "mdi:texture-box"
    _DESCRIPTION: Final = {EnumManagedLabelKind.PERSON: f"{ItemLabel.DESCRIPTION_MARK} Personenlabel",
                           EnumManagedLabelKind.CATEGORY: f"{ItemLabel.DESCRIPTION_MARK} Kategorielabel",
                           EnumManagedLabelKind.SUB_AREA: f"{ItemLabel.DESCRIPTION_MARK} Unterbereichslabel"}
    # endregion

    # new
    # region
    def __init__(self, *,
                 save_load_adapter_label: SaveLoadAdapterLabel,
                 save_load_adapter_device: SaveLoadAdapterDevice,
                 save_load_adapter_person: SaveLoadAdapterPerson,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 save_load_adapter_settings: SaveLoadAdapterSettings) -> None:
        """``save_load_adapter_label`` und ``save_load_adapter_device`` laden und speichern, was angeglichen wird;
        die übrigen liefern das Soll.
        """
        self._save_load_adapter_label: Final[SaveLoadAdapterLabel] = save_load_adapter_label
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_sub_area: Final[SaveLoadAdapterSubArea] = save_load_adapter_sub_area
        self._save_load_adapter_settings: Final[SaveLoadAdapterSettings] = save_load_adapter_settings
    # endregion

    # methods
    # region
    @override
    async def run(self) -> None:
        """Lädt die Geräte einmal und reicht sie an alle Schritte weiter.
        Die Schritte ändern und speichern genau diese Objekte, deshalb sehen
        spätere Schritte den neuen Stand. Einzige Ausnahme: Löscht Schritt 1
        ein selbst angelegtes Label, nimmt HA es selbst von den Geräten; dann
        werden die Geräte neu geladen, sonst schriebe Schritt 5 die gelöschte
        ID mit zurück.
        """
        devices = self._load_devices()
        wanted = {(item.kind, item.target_id): item for item in self._wanted(devices)}
        labels = {label.id: label for label in self._save_load_adapter_label.load_all()}
        for label_id in self._save_load_adapter_label.stored_ids():
            if label_id not in labels:
                self._save_load_adapter_label.discard(label_id)
        managed = {_target(label): label for label in labels.values() if label.is_managed}
        removed_in_ha = False
        for target in [target for target in managed if target not in wanted]:
            removed_in_ha |= self._drop(managed.pop(target), labels, devices)
        if removed_in_ha:
            devices = self._load_devices()
        names = self._names(wanted, managed, labels)
        self._rename(names, managed, labels)
        for target, name in names.items():
            if target not in managed:
                managed[target] = self._create(wanted[target], name)
        for target, item in wanted.items():
            self._look(managed[target], item)
        self._place_devices(wanted, managed, devices)

    def _wanted(self, devices: list[ItemDevice]) -> list[LabelWanted]:
        """Soll aus Settings, Geräten, Personen, Kategorien und Unterbereichen; feste Reihenfolge für neue Namen."""
        settings = self._save_load_adapter_settings.load_main()
        result: list[LabelWanted] = []
        if settings.get(SettingsMemberKey.PERSON_LABELS):
            result += self._wanted_persons(devices)
        if settings.get(SettingsMemberKey.CATEGORY_LABELS):
            result += self._wanted_categories(devices, default_color=settings.get(SettingsMemberKey.CATEGORY_COLOR))
        if settings.get(SettingsMemberKey.SUBAREA_MODE) is EnumSubareaMode.LABEL:
            result += self._wanted_sub_areas(devices, default_color=settings.get(SettingsMemberKey.SUBAREA_COLOR))
        kinds = list(EnumManagedLabelKind)
        return sorted(result, key=lambda item: (kinds.index(item.kind), item.base_name.casefold(), item.target_id))

    def _wanted_persons(self, devices: list[ItemDevice]) -> list[LabelWanted]:
        """Ein Label je Person, der mindestens ein Gerät gehört."""
        persons = {person.id: person for person in self._save_load_adapter_person.load_all()}
        carriers = _carriers(devices, lambda device: [device.get(DeviceMemberKey.PERSON_ID)])
        return [LabelWanted(kind=EnumManagedLabelKind.PERSON,
                            target_id=person_id,
                            base_name=person.get(PersonMemberKey.NAME),
                            icon=person.display_icon or self._PERSON_ICON,
                            color=person.get(PersonMemberKey.COLOR),
                            device_ids=device_ids)
                for person_id, device_ids in carriers.items()
                if (person := persons.get(person_id)) is not None]

    def _wanted_categories(self, devices: list[ItemDevice], *, default_color: str | None) -> list[LabelWanted]:
        """Die ganze Kette hängt am Gerät: Kategorie und alle Elternkategorien, die als Label gelten."""
        categories = {category.id: category for category in self._save_load_adapter_category.load_all()}
        carriers = _carriers(devices,
                             lambda device: [category.id
                                             for category in _chain(device.get(DeviceMemberKey.CATEGORY_ID),
                                                                    categories)])
        result: list[LabelWanted] = []
        for category_id, device_ids in carriers.items():
            category = categories[category_id]
            ancestors = _chain(category.get(CategoryMemberKey.PARENT_ID), categories)
            if category.effective_ha_label(ancestors=ancestors):
                result.append(LabelWanted(kind=EnumManagedLabelKind.CATEGORY,
                                          target_id=category_id,
                                          base_name=category.get(CategoryMemberKey.NAME),
                                          icon=category.get(CategoryMemberKey.ICON),
                                          color=category.effective_color(ancestors=ancestors, default=default_color),
                                          device_ids=device_ids))
        return result

    def _wanted_sub_areas(self, devices: list[ItemDevice], *, default_color: str | None) -> list[LabelWanted]:
        """Ein Label je Unterbereich mit mindestens einem Gerät."""
        sub_areas = {sub_area.id: sub_area for sub_area in self._save_load_adapter_sub_area.load_all()}
        carriers = _carriers(devices, lambda device: [device.get(DeviceMemberKey.SUB_AREA_ID)])
        return [LabelWanted(kind=EnumManagedLabelKind.SUB_AREA,
                            target_id=sub_area_id,
                            base_name=sub_area.get(SubAreaMemberKey.NAME),
                            icon=sub_area.get(SubAreaMemberKey.ICON) or self._SUB_AREA_ICON,
                            color=sub_area.get(SubAreaMemberKey.COLOR) or default_color,
                            device_ids=device_ids)
                for sub_area_id, device_ids in carriers.items()
                if (sub_area := sub_areas.get(sub_area_id)) is not None]

    def _drop(self, label: ItemLabel, labels: dict[str, ItemLabel], devices: list[ItemDevice]) -> bool:
        """Schritt 1: selbst angelegte löschen, übernommene freigeben.
        Liefert ``True``, wenn HA das Label gelöscht und dabei selbst von den
        Geräten genommen hat (``devices`` ist dann veraltet).
        """
        if label.get(LabelMemberKey.CREATED):
            self._save_load_adapter_label.remove(label)
            del labels[label.id]
            return True
        for device in devices:
            if label.id in device.get(DeviceMemberKey.LABEL_IDS):
                device.remove_labels(frozenset({label.id}))
                self._save_load_adapter_device.save(device)
        label.release()
        if label.has_own_description:
            label.set(LabelMemberKey.DESCRIPTION, None)
        self._save_load_adapter_label.save(label)
        return False

    def _load_devices(self) -> list[ItemDevice]:
        """Nur Geräte, die es in HA gibt; gelöschte tragen keine Labels."""
        return [device for device in self._save_load_adapter_device.load_all() if device.exists]

    @staticmethod
    def _names(wanted: dict[_Target, LabelWanted],
               managed: dict[_Target, ItemLabel],
               labels: dict[str, ItemLabel]) -> dict[_Target, str]:
        """Schritt 2: Namen mit Zähler; andere Labels und übernommene blockieren, übernommene behalten ihren.
        Wer den Namen in HA schon trägt, kommt vor neuen; so rücken Ziffern nur
        nach, wenn ein Name frei wird (E27).
        """
        own = {label.id for label in managed.values() if label.get(LabelMemberKey.CREATED)}
        taken = [label.get(LabelMemberKey.NAME) for label in labels.values() if label.id not in own]

        def rank(target: _Target) -> int:
            label = managed.get(target)
            return name_rank(None if label is None else label.get(LabelMemberKey.NAME), wanted[target].base_name)

        names: dict[_Target, str] = {}
        for target in sorted(wanted, key=rank):
            item = wanted[target]
            label = managed.get(target)
            if label is not None and not label.get(LabelMemberKey.CREATED):
                continue
            names[target] = unique_name(item.base_name, taken)
            taken.append(names[target])
        return names

    def _rename(self,
                names: dict[_Target, str],
                managed: dict[_Target, ItemLabel],
                labels: dict[str, ItemLabel]) -> None:
        """Selbst angelegte umbenennen; hält ein anderes unserer Labels den Namen, erst dieses auf einen Platzhalter,
        weil HA einen vergebenen Namen ablehnt.
        """
        own = {target: managed[target] for target in names if target in managed}
        for target, name in names.items():
            label = own.get(target)
            if label is None or label.get(LabelMemberKey.NAME) == name:
                continue
            holder = next((other for other in own.values()
                           if other is not label and other.get(LabelMemberKey.NAME).casefold() == name.casefold()),
                          None)
            if holder is not None:
                holder.rename(unique_name(self._TEMP_NAME,
                                          [other.get(LabelMemberKey.NAME) for other in labels.values()]))
                self._save_load_adapter_label.save(holder)
        for target, label in own.items():
            if label.get(LabelMemberKey.NAME) != names[target]:
                label.rename(names[target])
                self._save_load_adapter_label.save(label)

    def _create(self, item: LabelWanted, name: str) -> ItemLabel:
        """Schritt 3: anlegen und als selbst angelegt pflegen."""
        label = self._save_load_adapter_label.create(name=name,
                                                     icon=item.icon,
                                                     color=item.color,
                                                     description=self._DESCRIPTION[item.kind])
        label.manage(item.kind, item.target_id, True)
        self._save_load_adapter_label.save(label)
        return label

    def _look(self, label: ItemLabel, item: LabelWanted) -> None:
        """Schritt 4: Farbe, Icon, Beschreibung; bei übernommenen nie eine Beschreibung des Nutzers überschreiben."""
        created = label.get(LabelMemberKey.CREATED)
        if item.color is not None or created:
            label.set(LabelMemberKey.COLOR, item.color)
        if item.icon is not None:
            label.set(LabelMemberKey.ICON, item.icon)
        if created or label.get(LabelMemberKey.DESCRIPTION) is None or label.has_own_description:
            label.set(LabelMemberKey.DESCRIPTION, self._DESCRIPTION[item.kind])
        self._save_load_adapter_label.save(label)

    def _place_devices(self,
                       wanted: dict[_Target, LabelWanted],
                       managed: dict[_Target, ItemLabel],
                       devices: list[ItemDevice]) -> None:
        """Schritt 5: Jedes Gerät trägt genau seine gepflegten Labels; normale bleiben unberührt."""
        managed_ids = frozenset(label.id for label in managed.values())
        for device in devices:
            should = frozenset(managed[target].id for target, item in wanted.items() if device.id in item.device_ids)
            current = device.get(DeviceMemberKey.LABEL_IDS) & managed_ids
            if current != should:
                device.remove_labels(current - should)
                device.add_labels(should - current)
                self._save_load_adapter_device.save(device)
    # endregion


def _target(label: ItemLabel) -> _Target:
    """Art und Ziel eines gepflegten Labels."""
    kind = label.get(LabelMemberKey.MANAGED_KIND)
    target_id = label.get(LabelMemberKey.MANAGED_TARGET_ID)
    if kind is None or target_id is None:
        raise RuntimeError(f"Label {label.id} ist nicht gepflegt")
    return kind, target_id


def _carriers(devices: list[ItemDevice],
              targets_of: Callable[[ItemDevice], Sequence[str | None]]) -> dict[str, frozenset[str]]:
    """Ziel-ID → IDs der Geräte, die es tragen; ``None`` übergehen."""
    result: dict[str, set[str]] = {}
    for device in devices:
        for target_id in targets_of(device):
            if target_id is not None:
                result.setdefault(target_id, set()).add(device.id)
    return {target_id: frozenset(device_ids) for target_id, device_ids in result.items()}


def _chain(category_id: str | None, categories: dict[str, ItemCategory]) -> tuple[ItemCategory, ...]:
    """Kategorie und ihre Elternkategorien, nächste zuerst; fehlende beenden die Kette."""
    chain: list[ItemCategory] = []
    while category_id is not None and category_id in categories and len(chain) < len(categories):
        category = categories[category_id]
        chain.append(category)
        category_id = category.get(CategoryMemberKey.PARENT_ID)
    return tuple(chain)

