"""Checks on the isolated keyless room economy."""

from collections import Counter
from copy import deepcopy

import pytest

from mental_rental.engine import Action, check
from mental_rental.finished_rooms import (
    Design,
    prepare,
    board,
    deal,
    inspect_month,
    stage,
    legal,
    use,
)
from mental_rental.model import setup
from mental_rental.profiles import assign
from mental_rental.room_run import simulate
from mental_rental.room_policy import Month, choose
from mental_rental.table import flatmates, house


def base():
    return assign(flatmates(), {p: "balanced" for p in ("P1", "P2", "P3", "P4")})


def put(r, s, p, name, t="R05"):
    i = next(k for k in r.cards if r.cards[k].name == name and k not in s.installed)
    zones = [s.decks["furnishings"]] + [v.hand for v in s.players.values()]
    next(z for z in zones if i in z).remove(i)
    s.installed[i] = (p, t)
    return i


def test_opening():
    b = base()
    r = prepare(b, Design())
    s, opening = deal(r, 42)
    ref = setup(b, 42)
    assert b.config["ownership_tokens_per_player"] == 6 and not b.scenario.get(
        "finished_rooms"
    )
    assert opening == deal(prepare(b, Design(target=13)), 42)[1]
    assert s.layout == ref.layout and s.order == ref.order
    for p in s.order:
        assert ref.players[p].hand == s.players[p].hand[:-1]
        assert sum(bool(r.cards[k].goal) for k in s.players[p].hand) == 2
    assert len(s.decks["opportunities"]) == 2
    with pytest.raises(ValueError):
        prepare(house(), Design())
    with pytest.raises(ValueError):
        Design(tokens=-1)


def test_slots_not_pieces():
    d = Design()
    r = prepare(base(), d)
    s, _ = deal(r, 42)
    p, q, u, _ = s.order
    put(r, s, p, "Herb pots")
    put(r, s, p, "Copper pans")
    assert board(r, s, d).points[p] == 0
    k = put(r, s, q, "Coffee maker")
    check(r, s)
    b = board(r, s, d)
    assert b.rent == 26 and b.points[p] == 3 and b.points[q] == 2
    s.players[q].hand.append(k)
    del s.installed[k]
    assert board(r, s, d).rent == 24 and board(r, s, d).points[q] == 0
    put(r, s, u, "Tile mural")
    first = next(iter(s.installed))
    s.installed[first] = (q, "R05")
    b = board(r, s, d)
    assert "R05" not in b.leaders and sum(b.points.values()) == 6


def test_owner_only_and_shared_pool():
    d = Design(tokens=1)
    r = prepare(base(), d)
    s, _ = deal(r, 42)
    p, q, u, _ = s.order
    put(r, s, p, "Breakfast bar")
    k = put(r, s, q, "Coffee maker")
    spent = Counter()
    used = set()
    for actor, fee in [(p, 0), (u, None), (u, 9)]:
        with pytest.raises(ValueError):
            use(r, s, d, actor, k, fee, spent, used)
    assert not used and not spent
    t = use(r, s, d, u, k, 1, spent, used)
    assert [t.players[i].cash for i in (p, q, u)] == [8, 9, 12]
    assert s.players[q].cash == 8 and spent[u] == 1
    with pytest.raises(ValueError):
        use(r, s, d, u, k, 0, Counter(), used)
    assert use(r, t, d, u, k, 0, Counter(), set()).players[u].cash == 17


def test_work_and_draw():
    d = Design()
    r = prepare(base(), d)
    s, _ = deal(r, 1)
    p = s.active
    put(r, s, p, "Breakfast bar")
    ref = deepcopy(s)
    for a in (Action("Work"), Action("Draw", mode="furnishings")):
        t = stage(r, s, d, a, Counter({p: 4}))
        assert t.actions[p] == 1 and not t.spent_keys
        assert t.players[p].cash == (16 if a.kind == "Work" else 8)
        check(r, t)
    for a in (
        Action("Draw", mode="opportunities"),
        Action("Event", s.players[p].hand[-1]),
    ):
        with pytest.raises(ValueError):
            stage(r, s, d, a, Counter())
    assert s == ref and Action("Work") in legal(r, s, d, Counter())


def test_private_goals_and_payout():
    d = Design()
    r = prepare(base(), d)
    s, _ = deal(r, 3)
    me, other, third, _ = s.order
    a = choose(r, s, d, me, Month(), "normal")
    s.players[other].hand, s.players[third].hand = (
        s.players[third].hand,
        s.players[other].hand,
    )
    assert a == choose(r, s, d, me, Month(), "normal")
    s.seat = 4
    s.round = 2
    s.strikes = 2
    dead, bill, _ = inspect_month(r, s, d, [], {me: "freeride"})
    assert bill.short == 6 and dead.status == "evicted" and not dead.winner
    assert s.strikes == 2


def test_replay_and_no_seller():
    trace = []
    d = Design(target=13, private=2)
    tactics = {p: "hold" for p in ("P1", "P2", "P3", "P4")}
    row = simulate(base(), 42, d, tactics, trace, "rooms")
    assert not row.get("trades")
    assert row == simulate(base(), 42, d, tactics, pricing="rooms")
    assert len(trace) == row["months"] + 1
    with pytest.raises(ValueError):
        simulate(base(), 42, d, {"P1": "unknown"})


def test_activation_turn_and_bedroom():
    from mental_rental.finished_rooms import use_turn

    d = Design(private=2, private_step=1)
    r = prepare(flatmates(), d)
    s, _ = deal(r, 39)
    p = s.active
    t = s.players[p].room
    for name in ["Monstera", "Reading lamp", "Art print", "Monstera"][
        : r.rooms[t].slots
    ]:
        k = put(r, s, p, name, t)
    b = board(r, s, d)
    assert b.points[p] == r.rooms[t].slots and b.rent == 24
    spent = Counter()
    used = set()
    out = use_turn(r, s, d, k, 0, spent, used)
    assert out.active != p and out.actions[p] == 1 and spent[p] == 1
    assert s.players[p].cash == 8 and out.players[p].cash == 10
    with pytest.raises(ValueError):
        use_turn(r, out, d, k, 0, Counter(), set())


def test_no_outstanding_rent_or_unknown_policy():
    from mental_rental.lease import outstanding

    with pytest.raises(ValueError):
        prepare(outstanding(flatmates()), Design())
    with pytest.raises(ValueError):
        simulate(base(), 4, Design(), {}, pricing="fake")


def test_bot_memory_changes_quotes_only():
    from mental_rental.room_market import worth_retrying

    r = prepare(base(), Design())
    s, _ = deal(r, 5)
    p, q = s.order[:2]
    k = s.players[p].hand[0]
    s.memory["rejected"] = {f"{p}/{k}/{q}": (2, 3, 8)}
    assert not worth_retrying(s, p, k, q, 2, 3)
    assert worth_retrying(s, p, k, q, 2, 4)
    assert worth_retrying(s, p, k, q, 1, 3)
