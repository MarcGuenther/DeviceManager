"""Ändert normale Labels und reagiert auf gelöschte.
Anlegen, ändern, löschen nur normaler Labels; Name unter allen Labels nur einmal, sonst Zähler.
Gepflegte Labels pflegt allein ``SyncLabel``; ``update``/``delete``
lehnen sie mit ``ErrorRule("protected")`` ab.
"""

import asyncio
from collections.abc import Callable
from typing import Final

from ...framework.converter import CONVERTER_JSON_STR, CONVERTER_JSON_STR_NULLABLE, JsonValueType
from ...framework.error import ErrorRule
from ...framework.naming import checked_name, unique_name
from ...framework.notifier import Notifier
from ...framework.service import Service
from ...framework.sync import Sync
from ..area.item_sub_area__member_key import SubAreaMemberKey
from ..area.item_sub_area__save_load_adapter import SaveLoadAdapterSubArea
from ..category.item_category__member_key import CategoryMemberKey
from ..category.item_category__save_load_adapter import SaveLoadAdapterCategory
from ..person.item_person__member_key import PersonMemberKey
from ..person.item_person__save_load_adapter import SaveLoadAdapterPerson
from .item_label import ItemLabel
from .item_label__enum_managed_label_kind import EnumManagedLabelKind
from .item_label__member_key import LabelMemberKey
from .item_label__save_load_adapter import SaveLoadAdapterLabel


class ServiceLabel(Service):
    """Ändert normale Labels und reagiert auf gelöschte."""

    # member
    # region
    _KIND_TEXT: Final = {EnumManagedLabelKind.PERSON: "Personen-Label",
                         EnumManagedLabelKind.CATEGORY: "Kategorie-Label",
                         EnumManagedLabelKind.SUB_AREA: "Unterbereichs-Label"}
    _SWITCH_OFF: Final = {EnumManagedLabelKind.PERSON: "Einstellungen → Personen als Labels",
                          EnumManagedLabelKind.CATEGORY: "Häkchen „Als Label in HA“ an der Kategorie",
                          EnumManagedLabelKind.SUB_AREA: "Einstellungen → Unterbereichs-Modus"}
    # endregion

    # new
    # region
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_label: SaveLoadAdapterLabel,
                 save_load_adapter_person: SaveLoadAdapterPerson,
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_sub_area: SaveLoadAdapterSubArea,
                 notifier: Notifier) -> None:
        """Die SaveLoadAdapter für Person, Kategorie und Unterbereich liefern den Namen für die Nachricht, die
        ``notifier`` zeigt. ``lock``, ``syncs`` und ``notify_updated`` gehören zum Rahmen von ``Service``.
        """
        super().__init__(lock=lock, syncs=syncs, notify_updated=notify_updated)
        self._save_load_adapter_label: Final[SaveLoadAdapterLabel] = save_load_adapter_label
        self._save_load_adapter_person: Final[SaveLoadAdapterPerson] = save_load_adapter_person
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_sub_area: Final[SaveLoadAdapterSubArea] = save_load_adapter_sub_area
        self._notifier: Final[Notifier] = notifier
    # endregion

    # methods
    # region
    async def create(self, *, name: str, icon: str | None, color: str | None, description: str | None) -> ItemLabel:
        """Neues normales Label in HA; bei gleichem Namen mit Zähler."""
        async def work() -> ItemLabel:
            free = self._free_name(checked_name(name), own_id=None)
            return self._save_load_adapter_label.create(name=free,
                                                        icon=icon,
                                                        color=color,
                                                        description=_cleaned(description))
        return await self._run(work)

    async def update(self, label_id: str, values: dict[str, JsonValueType]) -> None:
        """``name`` (mit Zähler), ``icon``, ``color``, ``description``; ein anderer Schlüssel → ``ErrorRule``."""
        async def work() -> None:
            label = self._normal_label(label_id)
            for key, value in values.items():
                match key:
                    case LabelMemberKey.NAME.name:
                        name = checked_name(CONVERTER_JSON_STR.from_json(value))
                        label.rename(self._free_name(name, own_id=label_id))
                    case LabelMemberKey.ICON.name:
                        label.set(LabelMemberKey.ICON, CONVERTER_JSON_STR_NULLABLE.from_json(value))
                    case LabelMemberKey.COLOR.name:
                        label.set(LabelMemberKey.COLOR, CONVERTER_JSON_STR_NULLABLE.from_json(value))
                    case LabelMemberKey.DESCRIPTION.name:
                        description = CONVERTER_JSON_STR_NULLABLE.from_json(value)
                        label.set(LabelMemberKey.DESCRIPTION, _cleaned(description))
                    case _:
                        raise ErrorRule(code="key_invalid", message=f"{key} lässt sich an einem Label nicht ändern")
            self._save_load_adapter_label.save(label)
        await self._run(work)

    async def delete(self, label_id: str) -> None:
        """Normales Label in HA löschen; HA entfernt es dabei von allen Geräten und Entitäten."""
        async def work() -> None:
            self._save_load_adapter_label.remove(self._normal_label(label_id))
        await self._run(work)

    async def handle_removed(self, label_id: str) -> None:
        """Label in HA gelöscht: war es gepflegt, Eintrag entfernen und Nachricht zeigen.
        Den Rest erledigt ``SyncLabel`` im Rahmen: Es legt das Label neu an
        und hängt es wieder an die Geräte (E34). Ein fremdes Label löst
        keine Syncs aus. Art und Ziel nennt unser Eintrag, weil HA das Label
        schon nicht mehr kennt; davon hängt ab, wo man es abschaltet.
        """
        async def work() -> bool:
            target = self._save_load_adapter_label.stored_target(label_id)
            if target is None: return False
            kind, target_id = target
            self._save_load_adapter_label.discard(label_id)
            self._notifier.notify(f"device_manager_label_{label_id}",
                                  "Device Manager: Label wiederhergestellt",
                                  f"Das Label „{self._target_name(kind, target_id)}“ wird vom Device Manager "
                                  f"gepflegt ({self._KIND_TEXT[kind]}) und wurde deshalb neu angelegt. Wenn du es "
                                  f"nicht mehr möchtest, schalte es im Device Manager ab: {self._SWITCH_OFF[kind]}.")
            return True
        await self._run_if_changed(work)

    def _normal_label(self, label_id: str) -> ItemLabel:
        """Label laden; ein gepflegtes → ``ErrorRule("protected")``."""
        label = self._save_load_adapter_label.load(label_id)
        if label.is_managed:
            raise ErrorRule(code="protected", message="Dieses Label wird vom Device Manager automatisch gepflegt.")
        return label

    def _free_name(self, name: str, *, own_id: str | None) -> str:
        """Name unter allen Labels nur einmal, sonst Zähler; ``own_id`` ist das eigene Label."""
        taken = [label.get(LabelMemberKey.NAME) for label in self._save_load_adapter_label.load_all()
                 if label.id != own_id]
        return unique_name(name, taken)

    def _target_name(self, kind: EnumManagedLabelKind, target_id: str) -> str:
        """Name der Person, Kategorie oder des Unterbereichs; gibt es das Ziel nicht mehr, dessen ID."""
        match kind:
            case EnumManagedLabelKind.PERSON:
                return self._save_load_adapter_person.load_or_new(target_id).get(PersonMemberKey.NAME)
            case EnumManagedLabelKind.CATEGORY:
                if self._save_load_adapter_category.exists(target_id):
                    return self._save_load_adapter_category.load(target_id).get(CategoryMemberKey.NAME)
            case EnumManagedLabelKind.SUB_AREA:
                if self._save_load_adapter_sub_area.exists(target_id):
                    return self._save_load_adapter_sub_area.load(target_id).get(SubAreaMemberKey.NAME)
        return target_id
    # endregion


def _cleaned(description: str | None) -> str | None:
    """Beschreibung ohne Leerraum außen; leer = keine (wie heute)."""
    return (description or "").strip() or None
