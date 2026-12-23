from copy import deepcopy
from dataclasses import replace
import pytest
from mental_rental.bargaining import observe, search
from mental_rental.commitments import Choice, strategic_vote
from mental_rental.engine import legal_actions
from mental_rental.experiments import variant
from mental_rental.household import rent_talk
from mental_rental.model import SCENARIO, load_rules, setup
from mental_rental.planner import plan, visible
from mental_rental.simulation import simulate, resume, replay
from mental_rental.social import (
    planners,
    trade_history,
    trust,
    help_token,
    rent_history,
)


@pytest.fixture
def r():
    return planners(load_rules(scenario=SCENARIO.with_name("powers.json")))


def test_lookahead_private_and_staged(r):
    s = setup(r, 18)
    p = s.active
    before = deepcopy(s)
    decision = plan(r, s, p, legal_actions(r, s, p))
    assert s == before and decision[1].count("→") == 2
    q = s.order[1]
    s.players[q].hand.clear()
    s.decks["furnishings"].reverse()
    s.streams.seed += 900
    s.memory["market"] = {q + s.order[2] + "F12#2": [1, 2]}
    assert visible(s, p) == visible(before, p)
    assert decision == plan(r, s, p, legal_actions(r, s, p))
    assert observe(r, s, p) == observe(r, before, p)


def test_price_memory_and_reciprocity(r):
    s = setup(r, 18)
    p = s.active
    terms, _, _ = search(r, observe(r, s, p), 24, [])
    item, cash = terms
    q = item.target
    offer = dict(terms=[vars(item), vars(cash)])
    trade_history(s, "OFFER_CREATED", offer)
    trade_history(s, "OFFER_REJECTED", offer)
    revised = search(r, observe(r, s, p), 24, [])
    assert not revised or revised[0] != terms
    assert not trust(s, p, q)
    trade_history(s, "TRADE_COMMITTED", offer)
    assert trust(s, p, q) == trust(s, q, p) == 1
    s.players[q].cash = 3
    assert help_token(r, s, p, q, ())
    s.distrust[p] = 3
    assert not help_token(r, s, p, q, ())
    s.month = 3
    rent_history(s, {p: {"paid": 7}, q: {"paid": 5}}, ())
    assert not s.memory["market"]


def test_pledges_depend_on_stakes_and_past_help(r):
    s = setup(r, 12)
    p, q = s.order[:2]
    r = variant(r, "minimum", p)
    v = Choice(1, 2, 1, False, False, 0)
    assert strategic_vote(r, s, p, v, (q,))[0] == 0
    assert strategic_vote(r, s, p, replace(v, eviction_risk=True), (q,))[0] == 1
    rent_history(s, {p: {"paid": 5}, q: {"paid": 7}}, ())
    assert strategic_vote(r, s, p, v, (q,))[0] == 1
    s.month = 12
    assert (
        strategic_vote(
            variant(r, "builder", p), s, p, replace(v, saving_for_item=True), ()
        )[0]
        == 1
    )


def test_rent_trade_refusal_and_last_chance(r):
    s = setup(r, 14)
    s.round = 2
    s.seat = 4
    s.actions = dict.fromkeys(s.order, 0)
    p, q = s.order[:2]
    s.players[p].cash = 1
    s.players[q].cash = 11
    split, lines = rent_talk(r, s)
    assert not split.trades and any(x["kind"] == "default" for x in lines)
    assert lines[-1]["kind"] == "reveal"
    s.strikes = 2
    split, lines = rent_talk(r, s)
    assert split.trades and sum(dict(split.shares).values()) == 24


def test_december_protects_lease(r):
    s = setup(r, 24)
    s.strikes = 2
    s.month = 12
    s.round = 2
    s.actions = dict.fromkeys(s.order, 0)
    p = s.active
    s.actions[p] = 1
    s.players[p].cash = 0
    a, why, _ = plan(r, s, p, legal_actions(r, s, p))
    assert a.kind == "Work" and "→" not in why


def test_ledger_resume_with_memory(tmp_path, r):
    path = tmp_path / "plan.jsonl"
    g = simulate(18, r, ledger=path)
    h = replay(path, r)
    assert h.states[-1] == g.final
    n = next(
        e["sequence"]
        for e in h.events
        if e["type"] == "RENT_SETTLED" and e["month"] == 6
    )
    assert h.states[n - 1].memory["ties"]
    other = tmp_path / "continued.jsonl"
    resume(r, path, h.snapshot(n), other)
    assert path.read_bytes() == other.read_bytes()
