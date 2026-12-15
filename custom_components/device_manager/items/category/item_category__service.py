"""Ändert Kategorien, jede Änderung im Rahmen von ``_run`` (Class Scheme.md, 2.4, 3.3)."""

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

UNASSIGNED_NAME: Final = "Nicht zugeordnet"
DEFAULT_CATEGORIES: Final = (("Geräte", "mdi:devices"),
                             ("Hilfsgeräte", "mdi:tools"),
                             ("Integrationen", "mdi:puzzle"))

_KEY: Final = CategoryMemberKey
_FLAGS: Final = {key.name: key for key in (_KEY.HA_LABEL, *_KEY.OFFERS)}
_ALLOWED: Final = {_KEY.PARENT_ID.name, _KEY.NAME.name, _KEY.ICON.name, _KEY.COLOR.name, *_FLAGS}


class ServiceCategory(Service):
    """Anlegen, ändern, verschieben, löschen; hält Namen unter Geschwistern eindeutig und den Baum kreisfrei.

    ``position`` nummeriert die Geschwister (0, 1, 2 …); nach jeder Änderung
    am Baum werden die betroffenen Geschwister neu nummeriert (2.4.2).
    """

    def __init__(self, *,
                 lock: asyncio.Lock,
                 syncs: tuple[Sync, ...],
                 notify_updated: Callable[[], None],
                 save_load_adapter_category: SaveLoadAdapterCategory,
                 save_load_adapter_device: SaveLoadAdapterDevice) -> None:
        super().__init__(lock=lock,
                         syncs=syncs,
                         notify_updated=notify_updated)
        self._save_load_adapter_category: Final[SaveLoadAdapterCategory] = save_load_adapter_category
        self._save_load_adapter_device: Final[SaveLoadAdapterDevice] = save_load_adapter_device

    async def create(self, *,
                     name: str,
                     icon: str | None,
                     parent_id: str | None,
                     values: dict[str, JsonValueType]) -> ItemCategory:
        """Neue Kategorie am Ende ihrer Geschwister; ``values`` wie bei ``update()``."""
        async def work() -> ItemCategory:
            _check_keys(values)
            self._check_parent(None,
                               parent_id)
            checked = checked_name(name)
            self._check_name_free(checked,
                                  parent_id=parent_id,
                                  own_id=None)
            category = self._save_load_adapter_category.create(name=checked,
                                                               icon=icon,
                                                               parent_id=parent_id,
                                                               position=len(self._children(parent_id)))
            self._apply(category,
                        values)
            self._save_load_adapter_category.save(category)
            return category
        return await self._run(work)

    async def update(self,
                     category_id: str,
                     values: dict[str, JsonValueType]) -> None:
        """``name``, ``icon``, ``color``, ``ha_label``, ``offer_…``, ``parent_id`` (ans Ende); sonst ``ErrorRule``."""
        async def work() -> None:
            category = self._save_load_adapter_category.load(category_id)
            self._apply(category,
                        values)
            self._save_load_adapter_category.save(category)
        await self._run(work)

    async def move(self,
                   category_id: str,
                   parent_id: str | None,
                   index: int | None) -> None:
        """Unter ``parent_id`` an Stelle ``index`` (``None`` = ans Ende)."""
        async def work() -> None:
            category = self._save_load_adapter_category.load(category_id)
            self._move(category,
                       parent_id,
                       index)
        await self._run(work)

    async def delete(self, category_id: str) -> None:
        """Unterkategorien rücken an ihre Stelle (gleiche Namen mit Zähler), Geräte nach „Nicht zugeordnet“."""
        async def work() -> None:
            category = self._save_load_adapter_category.load(category_id)
            parent_id = category.get(_KEY.PARENT_ID)
            siblings = self._children(parent_id)
            position = siblings.index(category)
            siblings.remove(category)
            taken = [sibling.get(_KEY.NAME) for sibling in siblings]
            children = self._children(category_id)
            for child in children:
                name = unique_name(child.get(_KEY.NAME),
                                   taken)
                child.rename(name)
                taken.append(name)
            self._place(siblings[:position] + children + siblings[position:],
                        parent_id)
            for device in self._save_load_adapter_device.load_by_category(category_id):
                device.set(DeviceMemberKey.CATEGORY_ID,
                           None)
                self._save_load_adapter_device.save(device)
            self._save_load_adapter_category.remove(category)
        await self._run(work)

    async def create_defaults(self) -> None:
        """Standardkategorien als ganz normale Kategorien; ``DeviceManager.start()`` ruft es bei leerem Abschnitt."""
        async def work() -> None:
            for position, (name, icon) in enumerate(DEFAULT_CATEGORIES):
                self._save_load_adapter_category.create(name=name,
                                                        icon=icon,
                                                        parent_id=None,
                                                        position=position)
        await self._run(work)

    def _apply(self,
               category: ItemCategory,
               values: dict[str, JsonValueType]) -> None:
        """Erst ``parent_id`` (der Name muss dann auf der neuen Ebene frei sein), dann die übrigen Schlüssel."""
        _check_keys(values)
        if _KEY.PARENT_ID.name in values:
            parent_id = CONVERTER_JSON_STR_NULLABLE.from_json(values[_KEY.PARENT_ID.name])
            if parent_id != category.get(_KEY.PARENT_ID):
                self._move(category,
                           parent_id,
                           None)
        for key, value in values.items():
            if key == _KEY.PARENT_ID.name:
                continue
            if key == _KEY.NAME.name:
                name = checked_name(CONVERTER_JSON_STR.from_json(value))
                self._check_name_free(name,
                                      parent_id=category.get(_KEY.PARENT_ID),
                                      own_id=category.id)
                category.rename(name)
            elif key == _KEY.ICON.name:
                category.set(_KEY.ICON,
                             CONVERTER_JSON_STR_NULLABLE.from_json(value) or SaveLoadAdapterCategory.DEFAULT_ICON)
            elif key == _KEY.COLOR.name:
                category.set(_KEY.COLOR,
                             CONVERTER_JSON_STR_NULLABLE.from_json(value) or None)
            else:
                category.set(_FLAGS[key],
                             CONVERTER_JSON_BOOL_NULLABLE.from_json(value))

    def _move(self,
              category: ItemCategory,
              parent_id: str | None,
              index: int | None) -> None:
        """Verschieben und beide Geschwisterreihen neu nummerieren; speichert alle Betroffenen."""
        old_parent_id = category.get(_KEY.PARENT_ID)
        self._check_parent(category.id,
                           parent_id)
        if parent_id != old_parent_id:
            self._check_name_free(category.get(_KEY.NAME),
                                  parent_id=parent_id,
                                  own_id=category.id)
            self._place(self._children(old_parent_id,
                                       without=category.id),
                        old_parent_id)
        siblings = self._children(parent_id,
                                  without=category.id)
        position = len(siblings) if index is None else min(max(index, 0), len(siblings))
        self._place(siblings[:position] + [category] + siblings[position:],
                    parent_id)

    def _place(self,
               categories: list[ItemCategory],
               parent_id: str | None) -> None:
        """Unter ``parent_id`` in dieser Reihenfolge nummerieren und speichern."""
        for position, category in enumerate(categories):
            category.move_to(parent_id=parent_id,
                             position=position)
            self._save_load_adapter_category.save(category)

    def _children(self,
                  parent_id: str | None,
                  *,
                  without: str | None = None) -> list[ItemCategory]:
        return [category for category in self._save_load_adapter_category.load_children(parent_id)
                if category.id != without]

    def _check_parent(self,
                      category_id: str | None,
                      parent_id: str | None) -> None:
        """Elternteil muss existieren und darf weder die Kategorie selbst noch eine ihrer Unterkategorien sein."""
        if parent_id is None:
            return
        if not self._save_load_adapter_category.exists(parent_id):
            raise ErrorNotFound(code="not_found",
                                message=f"Kategorie {parent_id} gibt es nicht")
        if category_id is None:
            return
        ancestors = self._save_load_adapter_category.load_ancestors(parent_id)
        if category_id == parent_id or any(ancestor.id == category_id for ancestor in ancestors):
            raise ErrorRule(code="move_into_self",
                            message="Kategorie lässt sich nicht in sich selbst oder ihre Unterkategorie verschieben")

    def _check_name_free(self,
                         name: str,
                         *,
                         parent_id: str | None,
                         own_id: str | None) -> None:
        """Unter Geschwistern nur einmal (ohne Groß-/Kleinschreibung); oben ist „Nicht zugeordnet“ reserviert."""
        lowered = name.casefold()
        reserved = parent_id is None and lowered == UNASSIGNED_NAME.casefold()
        if reserved or any(sibling.get(_KEY.NAME).casefold() == lowered
                           for sibling in self._children(parent_id, without=own_id)):
            raise ErrorRule(code="duplicate_name",
                            message=f"Eine Kategorie „{name}“ gibt es auf dieser Ebene bereits")


def _check_keys(values: dict[str, JsonValueType]) -> None:
    """Vor jeder Änderung: ein unbekannter Schlüssel → ``ErrorRule("key_invalid")``, nichts geändert."""
    for key in values:
        if key not in _ALLOWED:
            raise ErrorRule(code="key_invalid",
                            message=f"{key} lässt sich an einer Kategorie nicht ändern")
