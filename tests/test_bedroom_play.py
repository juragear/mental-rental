"""Position-based decisions and same-turn counterfactuals for the seats study."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bedroom_cards import FURNITURE, GOALS
from mental_rental.bedroom_play import choose, compare
from mental_rental.bedrooms import Home, SEATS, moves, stage, start, validate


def scene():
    s = Home(4, {p: [] for p in SEATS}, FURNITURE.copy(), GOALS.copy())
    s.rooms["P1"] = ["F09#1"]
    s.deck.remove("F09#1")
    s.deck.remove("F17#1")
    return s


def test_alternative_supplies_when_placing_the_coffee_maker():
    s = scene()
    s.hands["P1"].append("F17#1")
    validate(s)
    before = deepcopy(s)
    for communal, room in [(False, "P1"), (True, "R05")]:
        c = choose(s, communal)
        assert c.move["kind"] == "Play" and c.move["room"] == room
        assert c.vp == 1
        t, _ = stage(s, dict(type="turn", index=c.move["index"], visit=c.visit))
        assert t.points["P1"] == 1 and t.doors[room] == ["P1"]
    assert s == before


@pytest.mark.parametrize("capacity", [1, 2, 4])
def test_preferred_room_and_best_legal_fallback(capacity):
    s = scene()
    s.rooms["P3"] = s.rooms["P1"]
    s.rooms["P1"] = []
    s.rooms["R05"] = ["F17#1"]
    s.turn = 2
    s.capacity = capacity
    s.doors = {"R05": ["P1"] if capacity == 1 else ["P1", "P2"]}
    validate(s)
    before = deepcopy(s)
    actual, unrestricted = compare(s)
    assert unrestricted.move["room"] == "R05" and unrestricted.vp == 1
    if capacity < 4:
        assert actual.move["room"] == "P3" and actual.vp == 0
        assert actual.score < unrestricted.score
    else:
        assert actual == unrestricted
    assert actual.move == moves(s)[actual.move["index"]] and s == before


@pytest.mark.parametrize("communal", [False, True])
def test_no_choice_depends_on_hidden_hands_seed_or_draw_order(communal):
    s = start(1610000)
    blind = replace(
        s,
        seed=0,
        hands={s.active: s.hands[s.active]},
        reserve=[],
        deck=["?"] * len(s.deck),
    )
    before = choose(s, communal)
    assert before == choose(blind, communal)
    s.deck.reverse()
    s.hands["P2"], s.hands["P3"] = s.hands["P3"], s.hands["P2"]
    assert choose(s, communal) == before


def test_rent_reserve_changes_last_action():
    s = scene()
    s.rooms["P1"].append("F17#1")
    s.turn = 4
    validate(s)
    assert choose(s).vp == 1
    s.cash["P1"] = 0
    assert choose(s).move["kind"] == "Work"
    s.turn = 8
    with pytest.raises(ValueError):
        choose(s)
