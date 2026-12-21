"""Tests für ItemCategory, Ebene 1 (Class Scheme.md, 2.4, 1.14)."""

import pytest

from custom_components.device_manager.python.framework.error import ErrorRule
from custom_components.device_manager.python.framework.item import EnumMemberSource, MemberKeySettable
from custom_components.device_manager.python.items.category import CategoryMemberKey, ItemCategory


def _category(*,
              id: str = "c1",
              parent_id: str | None = None,
              color: str | None = None,
              ha_label: bool | None = None,
              offer_areas: bool | None = None) -> ItemCategory:
    return ItemCategory(id=id,
                        name="Licht",
                        icon="mdi:lightbulb",
                        parent_id=parent_id,
                        position=0,
                        color=color,
                        ha_label=ha_label,
                        offer_areas=offer_areas,
                        offer_labels=None,
                        offer_persons=None)


def test_is_top_level() -> None:
    assert _category().is_top_level
    assert not _category(parent_id="p").is_top_level


def test_rename_strips_and_sets_name() -> None:
    category = _category()
    category.rename("  Lampen  ")
    assert category.get(CategoryMemberKey.NAME) == "Lampen"
    assert category.changes(EnumMemberSource.DM) == {CategoryMemberKey.NAME: "Lampen"}


@pytest.mark.parametrize("name", ["", "   "])
def test_rename_rejects_empty_name(name: str) -> None:
    with pytest.raises(ErrorRule) as caught:
        _category().rename(name)
    assert caught.value.code == "name_empty"


def test_rename_accepts_50_and_rejects_51_characters() -> None:
    category = _category()
    category.rename("x" * 50)
    with pytest.raises(ErrorRule) as caught:
        category.rename("x" * 51)
    assert caught.value.code == "name_too_long"
    assert category.get(CategoryMemberKey.NAME) == "x" * 50


def test_move_to_sets_parent_and_position() -> None:
    category = _category()
    category.move_to(parent_id="p",
                     position=3)
    assert category.changes(EnumMemberSource.DM) == {CategoryMemberKey.PARENT_ID: "p",
                                                     CategoryMemberKey.POSITION: 3}


def test_effective_ha_label_own_then_ancestor_then_true() -> None:
    top = _category(id="top",
                    ha_label=False)
    middle = _category(id="middle",
                       parent_id="top")
    assert _category(ha_label=True,
                     parent_id="middle").effective_ha_label(ancestors=(middle, top)) is True
    assert _category(parent_id="middle").effective_ha_label(ancestors=(middle, top)) is False
    assert _category().effective_ha_label(ancestors=()) is True


def test_effective_color_own_then_ancestor_then_default() -> None:
    top = _category(id="top",
                    color="red")
    assert _category(color="blue").effective_color(ancestors=(top,),
                                                   default="grey") == "blue"
    assert _category().effective_color(ancestors=(top,),
                                       default="grey") == "red"
    assert _category().effective_color(ancestors=(),
                                       default="grey") == "grey"


def test_effective_offer_own_then_ancestor_then_false() -> None:
    top = _category(id="top",
                    offer_areas=True)
    key = CategoryMemberKey.OFFER_AREAS
    assert _category(offer_areas=False).effective_offer(key=key,
                                                        ancestors=(top,)) is False
    assert _category().effective_offer(key=key,
                                       ancestors=(top,)) is True
    assert _category().effective_offer(key=key,
                                       ancestors=()) is False


def test_effective_offer_rejects_key_outside_offers() -> None:
    with pytest.raises(ErrorRule) as caught:
        _category().effective_offer(key=CategoryMemberKey.HA_LABEL,
                                    ancestors=())
    assert caught.value.code == "offer_key_invalid"


def test_offer_keys_are_settable() -> None:
    category = _category()
    for key in CategoryMemberKey.OFFERS:
        category.set(key, True)
    assert all(isinstance(key, MemberKeySettable) for key in CategoryMemberKey.OFFERS)
    assert len(category.changes(EnumMemberSource.DM)) == 3
