"""Bedroom installations during shared visits and optional replacement credit."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bedroom_cards import EDITIONS, FURNITURE, GOALS, get_card
from mental_rental.bedroom_play import choices
from mental_rental.bedrooms import COMMON, SEATS, Home, moves, stage, start, validate
from mental_rental.model import Data


@pytest.fixture(params=["visit", "tradein"])
def edition(request) -> str:
    return request.param


def scene(edition: str, hand: list[str], bed: list[str], kitchen: list[str]) -> Home:
    s = Home(
        1,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        turn=1,
        doors={"R05": ["P1"]},
        edition=edition,
    )
    for k in hand + bed + kitchen:
        (s.deck if k in FURNITURE else s.reserve).remove(k)
    s.hands["P2"], s.rooms["P2"], s.rooms["R05"] = hand, bed, kitchen
    validate(s)
    return s


def plays(s: Home, room: str, install: str = "P2") -> list[Data]:
    return [
        m
        for m in moves(s)
        if m["kind"] == "Play"
        and m["room"] == room
        and m.get("install", room) == install
    ]


def test_same_cards_and_opening_but_distinct_rules(edition):
    assert len({EDITIONS[e] for e in ("links2", "visit", "tradein")}) == 3
    baseline = start(31, edition="links2")
    assert start(31, edition=edition) == replace(baseline, edition=edition)
    for key in FURNITURE + GOALS:
        assert get_card(key, edition) == get_card(key, "links2")
    with pytest.raises(ValueError):
        start(31, capacity=4, edition=edition)


def test_one_open_seat_and_no_play_at_rent(edition):
    s = scene(edition, ["F06#1", "F12#1"], [], ["F17#1"])
    assert not plays(replace(s, edition="links2"), "R05")
    for room in ("P2", *COMMON):
        [m] = plays(s, room)
        assert m["card"] == "F06#1"
    assert not plays(s, "R05", "P1")
    assert {m["card"] for m in plays(s, "R05", "R05")} == {"F12#1"}
    [kitchen] = plays(s, "R05")
    full = replace(s, month=4, turn=2, doors={"R05": ["P4", "P1"]})
    validate(full)
    assert full.active == "P2" and not any(m["room"] == "R05" for m in moves(full))
    rent = replace(s, turn=8, doors={})
    assert not moves(rent)
    with pytest.raises(ValueError):
        stage(rent, dict(type="turn", index=kitchen["index"], visit=None))


def test_solo_visit_cannot_spend_anticipated_reward_or_use_goal(edition):
    s = scene(edition, ["F06#1", "O04#1"], [], ["F17#1"])
    s.doors.clear()
    s.cash["P2"] = 1
    assert not plays(s, "R05")
    s.cash["P2"] = 2
    [play] = plays(s, "R05")
    [effect] = play["visits"]
    assert effect["effect"] == "F06#1" and "partner" not in effect
    after, _ = stage(s, dict(type="turn", index=play["index"], visit=0))
    assert after.cash["P2"] == after.points["P2"] == 1
    assert after.hands["P2"] == ["O04#1"]


@pytest.mark.parametrize(
    "effect,actor,partner,vp",
    [(None, 7, 8, 0), ("F11#1", 8, 9, 1), ("F06#1", 8, 8, 1), ("O04#1", 9, 10, 1)],
)
def test_one_effect_from_updated_bedroom_or_goal(edition, effect, actor, partner, vp):
    s = scene(edition, ["F11#1", "O04#1"], ["F06#1"], ["F17#1", "F20#1"])
    old = deepcopy(s)
    [play] = [m for m in plays(s, "R05") if not m["returns"]]
    assert play["rent"] == s.rent == 23
    effects = [v["effect"] for v in play["visits"]]
    assert sorted(effects) == ["F06#1", "F11#1", "O04#1"]
    body = dict(
        type="turn",
        index=play["index"],
        visit=effects.index(effect) if effect else None,
    )
    after, row = stage(s, body)
    validate(after)
    assert row["install"] == "P2" and row["room"] == "R05"
    assert row["cost"] == play["cost"] == 1
    assert after.doors == {"R05": ["P1", "P2"]} and after.turn == 2
    assert after.rooms == dict(s.rooms, P2=["F06#1", "F11#1"])
    assert after.deck == s.deck and after.rent == s.rent
    assert after.cash == dict(s.cash, P2=actor, P1=partner)
    assert after.points == dict(s.points, P2=vp)
    assert after.hands["P2"] == ([] if effect == "O04#1" else ["O04#1"])
    with pytest.raises(ValueError):
        stage(s, dict(body, visit=[0, 1]))
    with pytest.raises(ValueError):
        stage(s, dict(body, install="P1"))
    assert s == old


def test_only_effect_draws_and_no_hidden_card_dependency(edition):
    s = scene(edition, ["F02#1"], [], ["F17#1"])
    s.hands["P1"].append(s.deck.pop())
    masked = replace(
        s, hands={"P2": s.hands["P2"]}, deck=["?"] * len(s.deck), reserve=[], seed=0
    )
    assert moves(s) == moves(masked) and choices(s) == choices(masked)
    [m] = plays(s, "R05")
    [v] = m["visits"]
    assert v["effect"] == "F02#1"
    after, _ = stage(s, dict(type="turn", index=m["index"], visit=0))
    assert after.hands["P2"] == s.deck[:1]
    assert after.hands["P1"] == s.hands["P1"] + s.deck[1:2]
    assert after.deck == s.deck[2:]


@pytest.mark.parametrize("room", ["P2", "R05"])
@pytest.mark.parametrize("edition,cost", [("links2", 5), ("visit", 5), ("tradein", 2)])
def test_two_returns_reduce_price_only_in_tradein(edition, cost, room):
    returned = ["F01#1", "F02#1"]
    s = scene(edition, ["F05#1"], returned + ["F03#1"], ["F12#1"])
    if edition == "links2" and room != "P2":
        assert not plays(s, room)
        return
    s.cash["P2"] = cost - 1
    assert all(m["returns"] != returned for m in plays(s, room))
    s.cash["P2"] = cost
    [m] = [m for m in plays(s, room) if m["returns"] == returned]
    after, row = stage(s, dict(type="turn", index=m["index"], visit=None))
    assert row["cost"] == m["cost"] == cost and after.cash["P2"] == 0
    assert after.hands["P2"] == returned and not after.discard
    assert after.rooms == dict(s.rooms, P2=["F03#1", "F05#1"])


def test_no_refund_or_activation_of_returned_item():
    s = scene("tradein", ["F01#1"], ["F06#1"], ["F17#1"])
    s.cash["P2"] = 0
    [m] = plays(s, "R05")
    assert m["returns"] == ["F06#1"] and not m["visits"]
    after, row = stage(s, dict(type="turn", index=m["index"], visit=None))
    assert after.hands["P2"] == ["F06#1"]
    assert row["cost"] == m["cost"] == after.cash["P2"] == 0


def test_communal_replacement_still_discards_at_full_price(edition):
    s = scene(edition, ["F11#1"], [], ["F20#1", "F17#1"])
    s.cash["P2"] = 0
    assert not plays(s, "R05", "R05")
    s.cash["P2"] = 1
    [m] = [m for m in plays(s, "R05", "R05") if m["returns"] == ["F20#1"]]
    after, row = stage(s, dict(type="turn", index=m["index"], visit=None))
    assert row["cost"] == m["cost"] == 1 and after.cash["P2"] == 0
    assert after.rent == m["rent"] == 20
    assert after.discard == ["F20#1"] and not after.hands["P2"]
    assert after.rooms == dict(s.rooms, R05=["F17#1", "F11#1"])
