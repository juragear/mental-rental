"""Player-facing Open House turn and inspection contracts, without bot policies."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.card_trial import card_trial
from mental_rental.engine import check
from mental_rental.finished_rooms import board, deal
from mental_rental.open_house import (
    DESIGN,
    Clearance,
    Visit,
    free,
    inspect_house,
    options,
    prepare_house,
    stage_home,
)
from mental_rental.table import flatmates
from mental_rental.territory import Action


WORK = Action("Work")
DRAW = Action("Draw", mode="furnishings")


@pytest.fixture()
def house():
    r = prepare_house(card_trial(flatmates(), "open"))
    s, _ = deal(r, 6512)
    return r, s


def put(s, key, p, room=None):
    zones = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    next(z for z in zones if key in z).remove(key)
    if room is None:
        s.players[p].hand.append(key)
    else:
        s.installed[key] = p, room


def move(house, key, returns=()):
    r, s = house
    return next(
        a for a in options(r, s, DESIGN) if a.card == key and a.returns == returns
    )


def reject(house, a, terms=(), visit=None):
    r, s = house
    before = deepcopy(s)
    with pytest.raises(ValueError):
        stage_home(r, s, DESIGN, a, terms, visit)
    assert s == before


def inspection(s, month=1):
    return replace(s, month=month, seat=4, round=2, actions=dict.fromkeys(s.order, 0))


def test_new_turn_requires_exact_edition(house):
    r, s = house
    with pytest.raises(ValueError):
        prepare_house(card_trial(flatmates(), "refit"))
    with pytest.raises(ValueError):
        options(r, s, replace(DESIGN, tokens=6))
    with pytest.raises(ValueError):
        inspect_house(r, s, DESIGN, {}, {})
    reject(house, Action("Use", "F17#1"))
    reject(house, Action("Home"))
    assert options(r, s, DESIGN)[:2] == [WORK, DRAW]


def test_choice_of_work_or_home_and_self_visit(house):
    r, s = house
    p, q, *_ = s.order
    put(s, "F17#1", p)
    v = Visit("F17#1", p)
    a = move(house, v.item)
    reject(house, WORK, visit=v)
    reject(house, a, visit=replace(v, fee=1))
    before = deepcopy(s)
    w, event = stage_home(r, s, DESIGN, WORK)
    assert w.active == q and w.players[p].cash == 16 and event["visit"] == {}
    t, rec = stage_home(r, s, DESIGN, a, visit=v)
    assert t.active == q and t.players[p].cash == 9
    assert t.memory["doors"] == {"R05": p}
    assert free(t, DESIGN, p) == 3 and rec["visit"]["refund"] == 0
    assert s == before


def test_clearance_needs_consent_even_against_a_controller(house):
    r, s = house
    p, q, u, _ = s.order
    put(s, "F24#1", q, "R06")
    put(s, "F21#1", u, "R06")
    put(s, "F27#1", p)
    check(r, s)
    assert board(r, s, DESIGN).leaders["R06"] == q
    before = deepcopy(s)
    a = move(house, "F27#1", ("F24#1",))
    assert a.approvals == (q,)
    assert s == before
    assert all(x.mode != "challenge" for x in options(r, s, DESIGN))
    reject(house, replace(a, mode="challenge", approvals=()))
    terms = (Clearance(q, 3, 2),)
    for bad in [
        (),
        (Clearance(u, 3, 2),),
        terms * 2,
        (Clearance(q, True),),
        (Clearance(q, 3, -1),),
        (Clearance(q, 7),),
    ]:
        reject(house, a, bad)
    reject(house, a, terms, visit=Visit("F24#1", q, 1, True))
    t, rec = stage_home(r, s, DESIGN, a, terms)
    assert s == before and t.players[q].cash == 11 and t.players[p].cash == 3
    assert rec["cost"] == 2 and rec["clearance"] == [dict(owner=q, cash=3, cover=2)]
    assert t.memory["cover"] == [(p, q, 2)]
    assert t.installed["F27#1"] == (p, "R06") and "F24#1" in t.players[q].hand
    assert board(r, t, DESIGN).leaders["R06"] == p


def test_two_owners_can_grant_or_block_a_single_deal(house):
    r, s = house
    p, q, u, _ = s.order
    put(s, "F11#1", q, "R05")
    put(s, "F12#1", u, "R05")
    put(s, "F13#1", p, "R05")
    put(s, "F20#1", p)
    a = move(house, "F20#1", ("F11#1", "F12#1"))
    terms = tuple(Clearance(owner, 1) for owner in a.approvals)
    assert {x.owner for x in terms} == {q, u}
    reject(house, a, terms[:1])
    reject(house, a, (Clearance(q, 4), Clearance(u, 3)))
    t, _ = stage_home(r, s, DESIGN, a, terms)
    assert [t.players[i].cash for i in (p, q, u)] == [4, 9, 9]
    assert "F11#1" in t.players[q].hand and "F12#1" in t.players[u].hand


def test_occupied_door_persists_after_a_swap_until_inspection(house):
    r, s = house
    p, q, u, _ = s.order
    put(s, "F17#1", q, "R05")
    put(s, "F14#1", u, "R05")
    put(s, "F16#1", q)
    v = Visit("F17#1", q, 1, True)
    t, rec = stage_home(r, s, DESIGN, DRAW, visit=v)
    assert rec["card"] == s.decks["furnishings"][0] and rec["card"] in t.players[p].hand
    assert rec["visit"]["host_cash"] == 2 and rec["visit"]["payout"] == 6
    assert t.players[q].cash == 11 and t.players[p].cash == 11
    assert t.active == q and t.memory["doors"] == {"R05": p}
    a = move((r, t), "F16#1", ("F17#1",))
    reject((r, t), a, visit=Visit("F16#1", q))
    current, _ = stage_home(r, t, DESIGN, a)
    assert current.installed["F16#1"] == (q, "R05")
    assert "F17#1" in current.players[q].hand
    reject((r, current), DRAW, visit=Visit("F16#1", q, 1, True))
    while current.active:
        current, _ = stage_home(r, current, DESIGN, WORK)
    bids = dict.fromkeys(current.order, 6)
    fresh, bill = inspect_house(r, current, DESIGN, bids, bids)
    assert current.memory["doors"] == {"R05": p}
    assert not fresh.memory["doors"] and bill.rent == 23 and not bill.short
    assert fresh.active == q and free(fresh, DESIGN, p) == 5
    next_turn, _ = stage_home(r, fresh, DESIGN, DRAW, visit=Visit("F16#1", q))
    assert next_turn.memory["doors"] == {"R05": q}


def test_bad_visits_do_not_reveal_or_remove_draws(house):
    r, s = house
    p, q, *_ = s.order
    put(s, "F06#1", q, s.players[q].room)
    put(s, "F13#1", q, "R05")
    put(s, "F17#1", q, "R05")
    for item in ("F06#1", "F13#1", "missing"):
        reject(house, DRAW, visit=Visit(item, q, 0, True))
    v = Visit("F17#1", q, 0, True)
    for invalid in (
        replace(v, owner=p),
        replace(v, consent=False),
        replace(v, fee=True),
        replace(v, fee=-1),
        replace(v, fee=9),
    ):
        reject(house, DRAW, visit=invalid)
    put(s, "F02#1", p)
    a = move(house, "F02#1")
    assert a.room == s.players[p].room
    reject(house, replace(a, room=s.players[q].room))
    reject(house, a, visit=replace(v, fee=7))
    t, _ = stage_home(r, s, DESIGN, DRAW, visit=v)
    assert t.players[q].cash == 10


def test_empty_deck_home_still_gives_a_visit(house):
    r, s = house
    p, q, *_ = s.order
    put(s, "F27#1", q, "R06")
    s.discards["furnishings"].extend(s.decks["furnishings"])
    s.decks["furnishings"] = []
    check(r, s)
    assert DRAW not in options(r, s, DESIGN)
    reject(house, DRAW)
    t, rec = stage_home(r, s, DESIGN, Action("Home"), visit=Visit("F27#1", q, 0, True))
    assert t.active == q and rec["card"] == ""
    assert rec["visit"]["drawn"] == rec["visit"]["host_drawn"] == []
    assert t.memory["doors"] == {"R06": p}


@pytest.mark.parametrize("stock", [4, 5])
def test_a_piece_can_be_reclaimed_when_no_token_is_free(house, stock):
    r, s = house
    p, q, *_ = s.order
    for key, room in [
        ("F11#1", "R05"),
        ("F12#1", "R05"),
        ("F21#1", "R06"),
        ("F43#1", "R07"),
        ("F41#1", "R08"),
    ][:stock]:
        put(s, key, p, room)
    if stock == 4:
        s.memory["doors"] = {"R08": p}
    put(s, "F16#1", q, "R05")
    put(s, "F38#1", p)
    check(r, s)
    assert free(s, DESIGN, p) == 0
    reject(house, DRAW, visit=Visit("F16#1", q, 0, True))
    a = move(house, "F38#1", ("F11#1",))
    reject(house, replace(a, returns=()))
    reject(house, a, visit=Visit("F38#1", p))
    t, _ = stage_home(r, s, DESIGN, a)
    assert free(t, DESIGN, p) == 0 and "F11#1" in t.players[p].hand


def test_unpaid_rent_blocks_objectives_and_early_victory():
    d = replace(DESIGN, target=1)
    r = prepare_house(card_trial(flatmates(), "open"), d)
    s = inspection(deal(r, 6512)[0])
    p, q, *_ = s.order
    assert "O08#1" in s.players[p].hand
    put(s, "F45#1", p, "R07")
    put(s, "F49#1", q, "R07")
    check(r, s)
    assert board(r, s, d).points[p] >= d.target
    promises = dict.fromkeys(s.order, 6)
    promises[p] = 5
    unpaid, bill = inspect_house(r, s, d, promises, {**promises, p: 4})
    assert bill.short == 1 and unpaid.status == "running" and unpaid.month == 2
    assert not unpaid.players[p].banked and "O08#1" in unpaid.players[p].hand
    paid, bill = inspect_house(r, s, d, promises, promises)
    assert not bill.short and paid.status == "survived" and paid.winner == p
    assert paid.players[p].banked == ["O08#1"] and "O08#1" not in paid.players[p].hand


@pytest.mark.parametrize(
    ("month", "strikes", "bid", "expected"),
    [
        (1, 0, 4, "running"),
        (1, 2, 4, "evicted"),
        (12, 0, 4, "evicted"),
        (12, 2, 5, "survived"),
    ],
)
def test_end_requires_a_paid_bill(house, month, strikes, bid, expected):
    r, opening = house
    p, q, *_ = opening.order
    s = inspection(opening, month)
    s.strikes = strikes
    s.memory = {"doors": {"R05": p}, "cover": [(p, q, 1)]}
    promises = dict.fromkeys(s.order, 5)
    bids = {**promises, p: bid}
    before = deepcopy(s)
    with pytest.raises(ValueError):
        inspect_house(r, s, DESIGN, promises, {**bids, p: 9})
    t, bill = inspect_house(r, s, DESIGN, promises, bids)
    assert t.status == expected and t.strikes == strikes + (bid < 5)
    assert bool(t.winner) == (expected == "survived") and bill.short == 5 - bid
    assert t.players[p].cash == 8 - bid and s == before
    assert t.memory["last_short"][p] == (bid < 5)
    assert not t.memory["doors"] and not t.memory["cover"]
    if expected == "running":
        assert (
            t.month == month + 1
            and t.round == 1
            and t.actions == dict.fromkeys(s.order, 2)
        )
    else:
        assert not options(r, t, DESIGN)
        with pytest.raises(ValueError):
            inspect_house(r, t, DESIGN, promises, bids)
