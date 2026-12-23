"""Physical continuity, legal roles and supply coverage for the bedroom trial."""

from collections import Counter

import pytest

from mental_rental.bedroom_cards import (
    CARDS,
    FURNITURE,
    GOALS,
    VERSION,
    Fixture,
    get_card,
)
from mental_rental.card_trial import card_trial, omitted
from mental_rental.table import flatmates


ROOMS = {"R05", "R06", "R07", "R08", "R09"}
ICONS = {"Coffee", "Focus", "Gear", "Fun", "Fresh"}


def test_same_open_house_inventory_and_furnishing_costs():
    old = card_trial(flatmates(), "open")
    removed = omitted(old)
    assert VERSION == "bedroom-cards-1"
    assert FURNITURE == [
        k for k, v in old.cards.items() if v.rooms and k not in removed
    ]
    assert GOALS == [k for k, v in old.cards.items() if v.goal]
    assert len(set(FURNITURE)) == 65 and len(set(GOALS)) == 10
    assert len(CARDS) == 45 + 8
    assert {k.split("#")[0] for k in FURNITURE + GOALS} == set(CARDS)
    for key in FURNITURE:
        current, previous = get_card(key), old.cards[key]
        assert current is CARDS[previous.id]
        assert (current.name, current.price, current.slots) == (
            previous.name,
            previous.price,
            previous.slots,
        )


def test_suppliers_and_recipes_are_distinct_roles():
    for key in FURNITURE:
        c = get_card(key)
        assert c.places and set(c.places) <= ROOMS | {"home"}
        assert 1 <= c.slots <= 2 and c.supplies in ICONS
        assert c.needs != c.supplies
        assert bool(c.needs) == ("home" in c.places)
    for key in GOALS:
        c = get_card(key)
        assert c.places == () and c.slots == c.price == 0
        assert not c.supplies and c.needs in ICONS
        assert c.vp == 2 and c.cash == c.draws == 0
    for c in CARDS.values():
        rewards = (c.cash, c.draws, c.vp)
        assert all(type(n) is int and n >= 0 for n in rewards)
        assert bool(c.needs) == any(rewards)
        assert not c.needs or c.needs in ICONS


def test_every_recipe_can_use_a_shared_supply_and_each_icon_can_score():
    shared, bedroom, goals = Counter(), Counter(), Counter()
    for key in FURNITURE:
        c = get_card(key)
        if set(c.places) & ROOMS:
            shared[c.supplies] += 1
        if "home" in c.places and c.vp:
            bedroom[c.needs] += 1
    for key in GOALS:
        goals[get_card(key).needs] += 1
    for symbol in ICONS:
        assert shared[symbol] > 1 and bedroom[symbol] > 0 and goals[symbol] > 0
    for room in ROOMS:
        supplies = {c.supplies for c in CARDS.values() if room in c.places}
        assert len(supplies) >= 2


def test_coffee_examples():
    maker = get_card("F17#1")
    assert maker == Fixture(
        "Coffee maker", 1, 2, ("home", "R05"), "Coffee", "Fresh", cash=4
    )
    assert get_card("F12#1").places == get_card("F20#1").places == ("R05",)
    desk, pc, late = [get_card(k) for k in ["F09#1", "F06#1", "O04#1"]]
    assert maker.supplies == desk.needs == pc.needs == late.needs
    assert maker.slots + desk.slots <= 3 and maker.slots + pc.slots <= 3
    assert desk.vp == 1 and pc.cash == 5
    assert late.name == "All-nighter" and late.vp == 2


@pytest.mark.parametrize("key", ["F17", "F17#2", "F45#2", "O04#2", "F99#1", ""])
def test_reject_cards_outside_the_physical_deck(key):
    with pytest.raises(ValueError, match="Unknown physical card"):
        get_card(key)
