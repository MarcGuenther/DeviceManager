"""Ändert Kategorien, jede Änderung im Rahmen von ``_run``."""

import asyncio
from collections.abc import Callable
from typing import Final

from ...framework.converter import (CONVERTER_JSON_BOOL_NULLABLE,
                                    CONVERTER_JSON_STR,
                                    CONVERTER_JSON_STR_NULLABLE,
                                    JsonValueType)
from ...framework.error import ErrorNotFound, ErrorRule
from ...framework.naming import checked_name, unique_name
from ...framework.service import Service
from ...framework.sync import Sync
from ..device.item_device__member_key import DeviceMemberKey
from ..device.item_device__save_load_adapter import SaveLoadAdapterDevice
from .item_category import ItemCategory
from .item_category__member_key import CategoryMemberKey
from .item_category__save_load_adapter import SaveLoadAdapterCategory


class ServiceCategory(Service):
    """Ändert Kategorien, jede Änderung im Rahmen von ``_run``."""

    # member
    # region
    UNASSIGNED_NAME: Final = "Nicht zugeordnet"
    DEFAULT_CATEGORIES: Final = (("Geräte", "mdi:devices"),
                                 ("Hilfsgeräte", "mdi:tools"),
                                 ("Integrationen", "mdi:puzzle"))
    _FLAGS: Final = {key.name: key for key in (CategoryMemberKey.HA_LABEL, *CategoryMemberKey.OFFERS)}
    _ALLOWED: Final = {CategoryMemberKey.PARENT_ID.name,
                       CategoryMemberKey.NAME.name,
                       CategoryMemberKey.ICON.name,
                       CategoryMemberKey.COLOR.name,
                       *_FLAGS}
    # endregion

    # new
    # region
    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_device: SaveLoadAdapterDevice) -> None:
        """``save_load_adapter_device`` lädt und speichert die Geräte einer gelöschten Kategorie.
        ``lock``, ``syncs`` und ``notify_updated`` gehören zum Rahmen von ``Service``.
        """
        super().__init__(lock=lock, syncs=syncs, notify_updated=notify_updated)
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device
    # endregion

    # methods
    # region
    async def create(self, *,
                     name: str,
                     icon: str | None,
                     parent_id: str | None,
                     values: dict[str, JsonValueType]) -> ItemCategory:
        """Neue Kategorie am Ende ihrer Geschwister.
        ``values`` sind weitere Werte je Schlüssel: ``color``, ``ha_label``, ``offer_…``; unbekannte → ``ErrorRule``.
        """
        async def work() -> ItemCategory:
            self._check_keys(values)
            self._check_parent(None, parent_id)
            checked = checked_name(name)
            self._check_name_free(checked, parent_id=parent_id, own_id=None)
            category = self._save_load_adapter_category.create(name=checked,
                                                               icon=icon,
                                                               parent_id=parent_id,
                                                               position=len(self._children(parent_id)))
            self._apply(category, values)
            self._save_load_adapter_category.save(category)
            return category
        return await self._run(work)

    async def update(self, category_id: str, values: dict[str, JsonValueType]) -> None:
        """Nur die Schlüssel in ``values`` ändern; unbekannte → ``ErrorRule``.
        Möglich sind ``name``, ``icon``, ``color``, ``ha_label``, ``offer_…`` und ``parent_id`` (ans Ende).
        """
        async def work() -> None:
            category = self._save_load_adapter_category.load(category_id)
            self._apply(category, values)
            self._save_load_adapter_category.save(category)
        await self._run(work)

    async def move(self, category_id: str, parent_id: str | None, index: int | None) -> None:
        """Unter ``parent_id`` an Stelle ``index`` (``None`` = ans Ende)."""
        async def work() -> None:
            category = self._save_load_adapter_category.load(category_id)
            self._move(category, parent_id, index)
        await self._run(work)

    async def delete(self, category_id: str) -> None:
        """Unterkategorien rücken an ihre Stelle (gleiche Namen mit Zähler), Geräte nach „Nicht zugeordnet“."""
        async def work() -> None:
            category = self._save_load_adapter_category.load(category_id)
            parent_id = category.get(CategoryMemberKey.PARENT_ID)
            siblings = self._children(parent_id)
            position = siblings.index(category)
            siblings.remove(category)
            taken = [sibling.get(CategoryMemberKey.NAME) for sibling in siblings]
            children = self._children(category_id)
            for child in children:
                name = unique_name(child.get(CategoryMemberKey.NAME), taken)
                child.rename(name)
                taken.append(name)
            self._place(siblings[:position] + children + siblings[position:], parent_id)
            for device in self._save_load_adapter_device.load_by_category(category_id):
                device.set(DeviceMemberKey.CATEGORY_ID, None)
                self._save_load_adapter_device.save(device)
            self._save_load_adapter_category.remove(category)
        await self._run(work)

    async def create_defaults(self) -> None:
        """``DEFAULT_CATEGORIES`` als ganz normale Kategorien anlegen, ohne Prüfung auf vorhandene.
        Sie haben keine festen IDs: Der Nutzer darf sie umbenennen und löschen wie jede andere.
        """
        async def work() -> None:
            for position, (name, icon) in enumerate(self.DEFAULT_CATEGORIES):
                self._save_load_adapter_category.create(name=name, icon=icon, parent_id=None, position=position)
        await self._run(work)

    def _apply(self, category: ItemCategory, values: dict[str, JsonValueType]) -> None:
        """Erst alle Werte am Item ändern, dann den Namen auf der Zielebene prüfen, ``parent_id`` zuletzt.
        Das Verschieben speichert sofort; davor muss jede Prüfung bestanden sein (E7).
        """
        self._check_keys(values)
        old_parent_id = category.get(CategoryMemberKey.PARENT_ID)
        parent_id = old_parent_id
        for key, value in values.items():
            match key:
                case CategoryMemberKey.PARENT_ID.name:
                    parent_id = CONVERTER_JSON_STR_NULLABLE.from_json(value)
                case CategoryMemberKey.NAME.name:
                    category.rename(CONVERTER_JSON_STR.from_json(value))
                case CategoryMemberKey.ICON.name:
                    category.set(CategoryMemberKey.ICON,
                                 CONVERTER_JSON_STR_NULLABLE.from_json(value) or SaveLoadAdapterCategory.DEFAULT_ICON)
                case CategoryMemberKey.COLOR.name:
                    category.set(CategoryMemberKey.COLOR, CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
                case _:
                    category.set(self._FLAGS[key], CONVERTER_JSON_BOOL_NULLABLE.from_json(value))
        if parent_id != old_parent_id:
            self._move(category, parent_id, None)
        elif CategoryMemberKey.NAME.name in values:
            self._check_name_free(category.get(CategoryMemberKey.NAME), parent_id=parent_id, own_id=category.id)

    def _move(self, category: ItemCategory, parent_id: str | None, index: int | None) -> None:
        """Verschieben und beide Geschwisterreihen neu nummerieren; speichert alle Betroffenen."""
        old_parent_id = category.get(CategoryMemberKey.PARENT_ID)
        self._check_parent(category.id, parent_id)
        if parent_id != old_parent_id:
            self._check_name_free(category.get(CategoryMemberKey.NAME), parent_id=parent_id, own_id=category.id)
            self._place(self._children(old_parent_id, without=category.id), old_parent_id)
        siblings = self._children(parent_id, without=category.id)
        position = len(siblings) if index is None else min(max(index, 0), len(siblings))
        self._place(siblings[:position] + [category] + siblings[position:], parent_id)

    def _place(self, categories: list[ItemCategory], parent_id: str | None) -> None:
        """Unter ``parent_id`` in dieser Reihenfolge nummerieren (0, 1, 2 …) und speichern."""
        for position, category in enumerate(categories):
            category.move_to(parent_id=parent_id, position=position)
            self._save_load_adapter_category.save(category)

    def _children(self, parent_id: str | None, *, without: str | None = None) -> list[ItemCategory]:
        """Kategorien unter ``parent_id`` in ihrer Reihenfolge, ohne die mit der ID ``without``."""
        return [category for category in self._save_load_adapter_category.load_children(parent_id)
                if category.id != without]

    def _check_keys(self, values: dict[str, JsonValueType]) -> None:
        """Ein unbekannter Schlüssel → ``ErrorRule("key_invalid")``."""
        for key in values:
            if key not in self._ALLOWED:
                raise ErrorRule(code="key_invalid", message=f"{key} lässt sich an einer Kategorie nicht ändern")

    def _check_parent(self, category_id: str | None, parent_id: str | None) -> None:
        """Elternteil muss existieren und darf weder die Kategorie selbst noch eine ihrer Unterkategorien sein.
        ``category_id`` ist ``None`` bei einer neuen Kategorie.
        """
        if parent_id is None: return
        if not self._save_load_adapter_category.exists(parent_id):
            raise ErrorNotFound(code="not_found", message=f"Kategorie {parent_id} gibt es nicht")
        if category_id is None: return
        ancestors = self._save_load_adapter_category.load_ancestors(parent_id)
        if category_id == parent_id or any(ancestor.id == category_id for ancestor in ancestors):
            raise ErrorRule(code="move_into_self",
                            message="Kategorie lässt sich nicht in sich selbst oder ihre Unterkategorie verschieben")

    def _check_name_free(self, name: str, *, parent_id: str | None, own_id: str | None) -> None:
        """Unter Geschwistern nur einmal (ohne Groß-/Kleinschreibung); oben ist „Nicht zugeordnet“ reserviert.
        ``own_id`` ist die Kategorie, die den Namen bekommt (``None`` bei einer neuen).
        """
        lowered = name.casefold()
        reserved = parent_id is None and lowered == self.UNASSIGNED_NAME.casefold()
        if reserved or any(sibling.get(CategoryMemberKey.NAME).casefold() == lowered
                           for sibling in self._children(parent_id, without=own_id)):
            raise ErrorRule(code="duplicate_name", message=f"Eine Kategorie „{name}“ gibt es auf dieser Ebene bereits")
    # endregion
