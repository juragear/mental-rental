from collections import Counter
from copy import deepcopy
from dataclasses import replace
from random import Random

import pytest

from mental_rental.bedroom import (
    ORIGINAL,
    Agent,
    choose,
    draw_count,
    order,
    place,
    plan,
    play,
    rent,
    seats,
    setup,
    settle,
    turn,
    winner,
)
from mental_rental.bedroom_deck import HOUSE, LABELS, item_uses


def test_deck_balanced_and_legal_in_each_room():
    assert item_uses(HOUSE.rooms) == Counter({s: 3 for s in LABELS})
    g = setup(14, HOUSE)
    assert len(set(name for room in HOUSE.rooms for name, _ in room)) == 12
    assert len(g.deck) == 48 and all(len(h) == 6 for h in g.hands)
    assert Counter(g.deck + sum(g.hands, [])) == Counter({s: 6 for s in LABELS})
    for r in range(4):
        initial = plan(g, r)
        for _ in range(3):
            _, s = plan(g, r)
            for item in s.split():
                g.hands[0].append(item)
                g = place(g, 0, r, item)
            g = settle(g, r, [5, 0, 0, 0], [8, 0, 0, 0])
        assert plan(g, r) == initial


@pytest.mark.parametrize(
    "params",
    [
        dict(rooms=HOUSE.rooms[:2]),
        dict(rooms=((("Bad", "DVD ghost mic"),),) + HOUSE.rooms[1:]),
        dict(rooms=((("Bad", "mic mic lights"),),) + HOUSE.rooms[1:]),
        dict(placements=4),
        dict(copies=1),
        dict(hand=0),
        dict(rent_loss=2),
        dict(target=0),
        dict(laps=0),
        dict(weeks=-1),
    ],
)
def test_unsupported_rules(params):
    with pytest.raises(ValueError):
        replace(HOUSE, **params)


def test_loss_is_optional_requires_shortfall_and_floors_at_zero():
    g = setup(0, replace(HOUSE, rent_loss=1))
    g.vp = [2, 0, 2, 2]
    before = deepcopy(g)
    assert rent(g, [6, 7, 8, 11], [8] * 4).vp == g.vp
    penalty = rent(g, [6, 7, 8, 9], [8] * 4)
    assert penalty.vp == [1, 0, 2, 2] and penalty.strikes == 1
    assert penalty.log[-1]["lost"] == [1, 0, 0, 0]
    assert g == before
    g.rules = HOUSE
    assert rent(g, [6, 7, 8, 9], [8] * 4).vp == g.vp


def test_no_hand_leak_or_forced_discard():
    g = setup(33, HOUSE)
    assert draw_count(g, 0) == 0
    a = seats(33)[0]
    expected = choose(g, a, Random(1))
    g.hands[1] = ["lights"] * 6
    assert choose(g, a, Random(1)) == expected
    g.hands[0] = ["DVD"] * 7
    assert draw_count(g, 0) == 0
    g.hands[0].clear()
    assert draw_count(g, 0) == 6
    g.deck.clear()
    assert draw_count(g, 0) == 0
    with pytest.raises(ValueError):
        draw_count(g, 4)


def test_bundle_only_one_room_and_stops_at_completion():
    g = setup(0, HOUSE)
    g.plans = [0] * 4
    g.hands[0] = "DVD popcorn projector pizza drinks speakers".split()
    before = deepcopy(g)
    t = turn(g, seats(0)[0], seats(0), Random(1))
    assert g == before and len(t.hands[0]) == 3 and t.vp == [5, 0, 0, 0]
    assert draw_count(t, 0) == 3
    assert len({e["room"] for e in t.log if e["kind"] == "place"}) == 1
    assert t.log[-1]["kind"] == "finish"


def test_target_and_week_boundary():
    g = setup(1, HOUSE)
    g.week = 9
    g.vp = [19, 20, 28, 29]
    with pytest.raises(ValueError):
        winner(g)
    assert winner(replace(g, rules=ORIGINAL)) == 3
    g.vp[2] = 30
    assert winner(g) == 2
    g.vp[2] = 28
    g.week = 10
    assert winner(g) == 3
    g.strikes = 3
    assert winner(g) == -1


def test_strategy_recognises_the_new_threshold():
    a = Agent(0, 0, 0, 0, 0)
    assert a.split([1, 2, 0], [15, 0, 0, 0], [0] * 4, Random(0), 30)[0] == [3, 1, 1, 0]
    assert a.split([1, 2, 0], [25, 0, 0, 0], [0] * 4, Random(0), 30)[0] == [5, 0, 0, 0]


@pytest.mark.parametrize(
    "rules", [HOUSE, replace(HOUSE, rent_loss=1), replace(HOUSE, placements=2)]
)
def test_replay_and_complete_week(rules):
    for seed in range(255300, 255310):
        g = play(seed, rules)
        assert g == play(seed, rules)
        assert min(g.vp + g.cash) >= 0
        turns = [e["seat"] for e in g.log if e["kind"] == "turn"]
        assert len(turns) == 4 * (g.week - (g.strikes == 3))
        if winner(g) >= 0:
            assert turns[-4:] == order(g.marker)
        assert Counter(
            g.deck + sum(g.hands, []) + [s for b in g.boards for s in b]
        ) == Counter(rules.items() * 6)
        assert sum(g.vp) == 5 * sum(e["kind"] == "finish" for e in g.log) - sum(
            sum(e["lost"]) for e in g.log if e["kind"] == "penalty"
        )
