from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bargaining import evaluate, observe, search, value, answer, sale
from mental_rental.engine import settle_month
from mental_rental.household import default_rent
from mental_rental.jobs import jobs
from mental_rental.lease import at_risk, miss_cost, trial
from mental_rental.model import setup
from mental_rental.negotiation import propose
from mental_rental.pricing import score_value, job_value, estimates


@pytest.fixture
def r():
    return jobs()


def move(s, card, p, room=None):
    for zone in [*s.decks.values(), *(v.hand for v in s.players.values())]:
        if card in zone:
            zone.remove(card)
            break
    if room:
        s.installed[card] = (p, room)
    else:
        s.players[p].hand.append(card)


def test_option_value_is_not_double_counted(r):
    s = setup(r, 14)
    p = s.active
    k = "O39#1"
    move(s, k, p)
    move(s, "F41#1", p, "R08")
    parts = estimates(r, s, p)[k]
    assert sum(parts.values()) == max(score_value(r, s, p, k), job_value(r, s, p, k, p))
    assert job_value(r, s, p, k, p) == 50
    s.spent_keys.append("R08")
    assert job_value(r, s, p, k, p) < 50
    s.month = 12
    assert job_value(r, s, p, k, p) == 0
    s.actions[p] = 1
    assert score_value(r, s, p, k) == 0


def test_goal_readiness_and_private_inputs(r):
    s = setup(r, 14)
    p, q = s.order[:2]
    k = "O21#1"
    move(s, k, p)
    move(s, "F11#1", q, "R05")
    for card in list(s.players[p].hand):
        if card.startswith("F"):
            s.players[p].hand.remove(card)
            s.decks["furnishings"].append(card)
    low = score_value(r, s, p, k)
    move(s, "F17#1", p)
    assert score_value(r, s, p, k) > low
    before = deepcopy(s)
    v = observe(r, s, p)
    assert s == before
    s.players[q].hand.clear()
    s.decks["furnishings"].reverse()
    assert observe(r, s, p) == v
    move(s, "F17#1", q, "R05")
    assert estimates(r, s, p)[k]["deny ready rival goal"] > 0


def test_live_goal_does_not_depend_on_already_holding_offer(r):
    s = setup(r, 14)
    p, q = s.order[:2]
    move(s, "O08#1", p)
    move(s, "F41#1", q, "R07")
    assert score_value(r, s, q, "O08#1") == 32
    assert value(r, observe(r, s, q), "O08#1")["future goal"] == 32


def test_job_counter_gets_one_dollar_of_margin(r):
    s = setup(r, 14)
    p, q = s.order[:2]
    k = "O08#1"
    move(s, k, p)
    move(s, "F31#1", q, "R09")
    move(s, "F41#1", q, "R07")
    s.players[q].cash = 10
    s.talk.update(counters=1, candidates=10)
    pending = propose(r, s, p, sale(p, q, k, 3))
    sig = pending.talk["pending"]
    out, kind, details = answer(r, pending, q, sig)
    assert kind == "COUNTEROFFER_CREATED"
    assert out.talk["pending"]["terms"][1]["value"] == 2
    assert details["evaluation"]["delta"] > 0
    assert details["counter"]["delta"] > details["evaluation"]["delta"]
    assert s.players[q].cash == 10


def test_seller_and_buyer_respect_goal_and_rent(r):
    s = setup(r, 14)
    p, q = s.order[:2]
    k = "O21#1"
    move(s, k, p)
    move(s, "F11#1", q, "R05")
    move(s, "F17#1", p, "R05")
    view = observe(r, s, p)
    listing = search(r, view, 24, [])
    assert k in view.live and (not listing or listing[0][0].value != k)
    s.players[q].cash = 8
    safe = evaluate(r, observe(r, s, q), p, k, 2)
    s.players[q].cash = 6
    assert evaluate(r, observe(r, s, q), p, k, 2)["delta"] < safe["delta"]


@pytest.mark.parametrize(
    "arm,month,gap,expected",
    [
        ("two", 1, 1, 1),
        ("one", 1, 1, 1),
        ("inspection", 2, 2, 1),
        ("renewal", 9, 2, 1),
        ("renewal", 10, 1, 3),
        ("inspection", 3, 1, 3),
        ("inspection", 3, 0, 0),
        ("arrears", 4, 5, 1),
        ("arrears", 4, 6, 2),
    ],
)
def test_optional_lease_trials(r, arm, month, gap, expected):
    t = trial(r, arm)
    s = setup(t, 14)
    s.seat = 4
    s.round = 2
    s.actions = dict.fromkeys(s.order, 0)
    s.month = month
    s.players["P1"].cash -= gap
    out, _ = settle_month(t, s, {}, default_rent(t, s))
    assert out.strikes == expected == miss_cost(t, month, gap)
    assert (out.status == "evicted") == at_risk(t, month, 0, gap)
    assert r.config["eviction_strikes"] == 3 and "lease_trial" not in r.scenario
    assert s.strikes == 0


def test_unrecognised_mode_fails(r):
    with pytest.raises(ValueError):
        trial(r, "unknown")


def test_risk_probe_only_with_spare_promises(r):
    from mental_rental.commitments import Choice, strategic_vote

    s = setup(r, 14)
    p = s.active
    r.scenario["agents"] = {p: "minimum"}
    vote = Choice(1, 3, 2, True, False, 0)
    assert strategic_vote(r, s, p, vote, ())[0] == 1
    r.scenario["risk_spare"] = True
    assert strategic_vote(r, s, p, vote, ())[0] == 0
    assert strategic_vote(r, s, p, replace(vote, promised_total=2), ())[0] == 1


def test_pricing_switch_preserves_old_ledger_and_manifest(tmp_path):
    from mental_rental.simulation import simulate, replay

    path = tmp_path / "v1.jsonl"
    old = jobs(pricing=False)
    legacy = simulate(12, old, ledger=path)
    assert replay(path, old).states[-1] == legacy.final
    with pytest.raises(ValueError):
        replay(path, jobs())
    assert simulate(12, jobs()).start.game_id != legacy.start.game_id
