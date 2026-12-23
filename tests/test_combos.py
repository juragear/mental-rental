from collections import Counter
from copy import deepcopy

import pytest

from mental_rental.combos import combos, configure
from mental_rental.elegant import elegant
from mental_rental.engine import (
    Action,
    legal_actions,
    resolve,
    settle_month,
    submit_turn,
)
from mental_rental.model import setup
from mental_rental.planner import plan, prefixes, visible
from mental_rental.simulation import replay, simulate
from mental_rental.territory import keys


def give(s, k, p, room=None):
    for pile in [*s.decks.values(), *(x.hand for x in s.players.values())]:
        if k in pile:
            pile.remove(k)
            if room:
                s.installed[k] = (p, room)
            else:
                s.players[p].hand.append(k)
            return
    raise AssertionError(k)


def test_costs_and_matching_fixture():
    old = elegant()
    base = deepcopy(old)
    r = configure(old)
    control = configure(old, "control")
    a, b, c = (setup(x, 22) for x in (old, r, control))
    assert old == base and len(old.cards) == 78 and len(r.cards) == 80
    assert a.players == b.players == c.players and b.decks == c.decks
    assert len({a.game_id, b.game_id, c.game_id}) == 3
    costs = r.scenario["household"]["event_tokens"]
    assert Counter(costs[x.id] for x in r.cards.values() if x.goal) == {
        0: 4,
        1: 4,
        2: 2,
    }
    assert control.scenario["household"] == old.scenario["household"]
    with pytest.raises(ValueError):
        configure(r)
    old.scenario["household"]["event_tokens"]["O04"] = 0
    with pytest.raises(ValueError):
        setup(old, 0)


def test_free_chain_leaves_paid_action_and_locks_duplicate_sale():
    r = combos()
    s = setup(r, 5)
    p = s.active
    for k in ("O07#1", "O50#1", "O04#1", "O08#1", "F11#1"):
        give(s, k, p)
    give(s, "F31#1", p, "R09")
    s.players[p].cash = 0
    before = deepcopy(s)
    choices = prefixes(r, visible(s, p), p, legal_actions(r, s, p))
    assert any(len(moves) == 3 for _, moves, _ in choices)
    assert s == before
    t = submit_turn(r, s, {}, "sale", p, (Action("Event", "O07#1"),))
    assert not any(a.card == "O50#1" for a in legal_actions(r, t, p))
    t = resolve(r, t, p, Action("Event", "O04#1"))
    bike = Action("Event", "O08#1")
    with pytest.raises(ValueError):
        resolve(r, t, p, bike)
    key = keys(r, t, p, bike)[0]
    u = submit_turn(r, t, {}, "bike", p, (bike,), key=key, signature=p)
    assert u.spent_keys == ["R09"] and u.players[p].cash == 11
    assert u.active == p and u.actions == s.actions and not u.used
    assert resolve(r, u, p, Action("Work")).players[p].cash == 19
    install = next(a for a in legal_actions(r, u, p) if a.card == "F11#1")
    v = resolve(r, u, p, install)
    assert v.players[p].cash == 11 - max(0, r.cards[install.card].price - 2)
    assert v.actions[p] == 1 and legal_actions(r, v, p) == [Action("End")]
    assert s == before


def test_zero_tokens_and_shared_payment():
    r = combos()
    s = setup(r, 9)
    p, q = s.order[:2]
    for code in ("O18#1", "O36#2", "O04#1"):
        give(s, code, p)
    one = next(a for a in legal_actions(r, s, p) if a.card == "O18#1")
    assert resolve(r, s, p, one).actions[p] == 1
    s.actions[p] = 1
    a = next(
        a for a in legal_actions(r, s, p) if a.card == "O36#2" and a.approvals == (q,)
    )
    with pytest.raises(ValueError):
        resolve(r, s, p, a)
    t = resolve(r, s, p, a, (q,))
    assert t.actions[p] == 0 and t.actions[q] == 1
    s.actions[p] = 0
    options = legal_actions(r, s, p)
    assert Action("End") in options and Action("Event", "O04#1") in options
    assert not any(x.kind == "Work" or x.approvals for x in options)
    assert resolve(r, s, p, Action("Event", "O04#1")).actions[p] == 0


def test_planner_cannot_peek_and_banks_a_ready_winning_goal():
    r = combos()
    s = setup(r, 12)
    p = s.active
    s.month = 12
    p = s.active
    s.actions[p] = 1
    give(s, "F41#1", p, "R07")
    give(s, "F31#1", p, "R09")
    give(s, "O08#1", p)
    s.players[p].cash = 15
    a = plan(r, s, p, legal_actions(r, s, p))
    assert a[0].card != "O08#1"
    for q in s.players:
        if q != p:
            s.players[q].hand.reverse()
    for pile in s.decks.values():
        pile.reverse()
    assert plan(r, s, p, legal_actions(r, s, p)) == a


def test_paid_rent_and_eviction_take_precedence():
    r = combos()
    r.config["victory_target"] = 2
    s = setup(r, 8)
    p, q = s.order[:2]
    s.seat = 4
    give(s, "F03#1", p, s.players[p].room)
    give(s, "F03#2", q, s.players[q].room)
    s.players[q].cash += 1
    t, _ = settle_month(r, s, {})
    assert t.winner == q and t.month == 1 and t.status == "survived"
    s.players[p].cash = 0
    t, _ = settle_month(r, s, {})
    assert not t.winner and t.month == 2 and t.strikes == 1
    s.strikes = 2
    t, _ = settle_month(r, s, {})
    assert not t.winner and t.status == "evicted"


def test_goal_can_cross_target_and_deadline_still_applies():
    r = combos()
    s = setup(r, 17)
    p = s.active
    s.seat = 4
    give(s, "F11#1", p, "R05")
    give(s, "O21#1", p)
    give(s, "F41#1", p, "R08")
    give(s, "O04#1", p)
    r.config["victory_target"] = r.cards["F11#1"].vp + r.cards["F41#1"].vp + 3
    t, _ = settle_month(r, s, {p: "O04#1"})
    assert t.winner == p and t.month == 1
    r.config["victory_target"] = 99
    s.month = 12
    t, _ = settle_month(r, s, {})
    assert t.winner == p and t.status == "survived"


def test_ledger_includes_individual_free_plays(tmp_path):
    r = combos()
    r.config["victory_target"] = 21
    path = tmp_path / "combo.jsonl"
    g = simulate(13, r, ledger=path)
    assert any(t["action"] == "Event" and not t["spent"] for t in g.turns)
    assert g.final == replay(path, r).states[-1]
    with pytest.raises(ValueError):
        replay(path, combos())
