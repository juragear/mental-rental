"""Public information, timing and tradeoffs for three saver behaviours."""

from copy import deepcopy

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.bargaining import evaluate, observe, quote, search
from mental_rental.ledger import replay
from mental_rental.model import setup
from mental_rental.opportunity_bots import (
    counter_for_margin,
    draw_premium,
    market,
    purchase,
    strategies,
)
from mental_rental.simulation import simulate
from mental_rental.social import upgrade
from mental_rental.table import flatmates, house


def move(s, k, p, room=None):
    piles = [*s.decks.values(), *(v.hand for v in s.players.values())]
    next(pile for pile in piles if k in pile).remove(k)
    if room:
        s.installed[k] = (p, room)
    else:
        s.players[p].hand.append(k)


def position(name):
    r = strategies(upgrade(flatmates()), {"P1": name})
    s = setup(r, 12)
    s.players["P2"].cash = 14
    move(s, "O04#1", "P1")
    return r, s


def test_no_policy_changes_the_rules_or_mutates_the_parent():
    base = upgrade(flatmates())
    original = deepcopy(base)
    for name in ("passive", "withhold", "speculate"):
        r = strategies(base, {"P1": name})
        assert base == original and r.cards == base.cards and r.config == base.config
        assert r.scenario == dict(
            base.scenario, planner=r.scenario["planner"], tactics={"P1": "bank"}
        )
    for seats in [{}, {"P2": "typo"}, {"P5": "passive"}]:
        with pytest.raises(ValueError):
            strategies(base, seats)
    for unsupported in (house(), flatmates(), upgrade(flatmates(), ["P2"])):
        with pytest.raises(ValueError):
            strategies(unsupported, {"P1": "withhold"})


def test_wait_for_public_demand_and_protect_a_ready_goal():
    r, s = position("withhold")
    k = "O04#1"

    def ask():
        return quote(r, observe(r, s, "P1"), k, "P2", 14, 8)

    assert ask() == 0
    move(s, "F44#1", "P2", "R08")
    assert ask() == 4
    s.players["P2"].cash = 10
    assert ask() == 0
    s.players["P2"].cash = 14
    s.month = 12
    assert ask() == 0
    s.month = 6
    s.installed["F44#1"] = ("P1", "R08")
    assert k not in market(r, s, "P1").reserves


def test_passive_does_not_offer_even_to_a_ready_buyer():
    r, s = position("passive")
    move(s, "F44#1", "P2", "R08")
    s.players["P1"].hand = ["O04#1"]
    assert search(r, observe(r, s, "P1"), 24, []) is None


def test_buying_for_resale_requires_someone_other_than_the_seller():
    r, s = position("speculate")
    move(s, "O04#1", "P3")
    move(s, "F44#1", "P2", "R08")
    s.players["P1"].cash = 15
    view = observe(r, s, "P1")
    k = "O04#1"
    assert counter_for_margin(view.trading, k, "P3", 4)
    assert not counter_for_margin(view.trading, k, "P2", 4)
    assert evaluate(r, view, "P3", k, 3)["components"]["resale premium"] > 0
    assert "resale premium" not in evaluate(r, view, "P2", k, 3)["components"]
    assert evaluate(r, view, "P3", k, 4)["delta"] < 1


def test_speculator_tracks_actual_cost_and_walks_away_if_no_margin():
    r, s = position("speculate")
    k = "O04#1"
    move(s, "F44#1", "P2", "R08")
    offer = {"terms": [dict(source="P3", target="P1", value=k), dict(value=4)]}
    purchase(r, s, offer)
    assert ("P2", k) not in market(r, s, "P1").asks
    offer["terms"][1]["value"] = 3
    purchase(r, s, offer)
    assert market(r, s, "P1").asks["P2", k] == 4
    purchase(r, s, {"terms": [dict(source="P1", target="P2", value=k), dict(value=4)]})
    assert k not in s.memory["purchases"]["P1"]


@pytest.mark.parametrize("name", ["withhold", "speculate"])
def test_pricing_cannot_read_rival_hands_or_the_draw_order(name):
    r, s = position(name)
    before = deepcopy(s)
    view = observe(r, s, "P1")
    assert before == s
    premium = draw_premium(r, s, "P1")
    assert (premium > 0) == (name == "speculate")
    s.players["P2"].hand, s.players["P3"].hand = (
        s.players["P3"].hand,
        s.players["P2"].hand,
    )
    s.decks["opportunities"].reverse()
    assert observe(r, s, "P1") == view
    assert draw_premium(r, s, "P1") == premium
    r.scenario["negotiation"]["attempts"] = 0
    assert draw_premium(r, s, "P1") == 0


def test_patient_seller_waits_for_a_use_for_cash_and_remembers_cost():
    base, s = position("withhold")
    r = strategies(base, {"P1": "withhold"}, patient=True)
    k = "O04#1"
    move(s, "F44#1", "P2", "R08")
    s.players["P1"].cash = 20
    assert market(base, s, "P1").asks["P2", k] == 4
    assert ("P2", k) not in market(r, s, "P1").asks
    s.players["P1"].cash = 7
    assert market(r, s, "P1").asks["P2", k] == 4
    purchase(r, s, {"terms": [dict(source="P4", target="P1", value=k), dict(value=5)]})
    assert ("P2", k) not in market(r, s, "P1").asks


def test_patient_resale_floor_survives_a_counteroffer_when_short():
    from mental_rental.bargaining import answer, sale
    from mental_rental.negotiation import propose

    base, s = position("withhold")
    r = strategies(base, {"P1": "withhold"}, patient=True)
    move(s, "F44#1", "P2", "R08")
    s.players["P1"].cash = 3
    k = "O04#1"
    purchase(r, s, {"terms": [dict(source="P4", target="P1", value=k), dict(value=4)]})
    first = propose(r, s, "P1", sale("P1", "P2", k, 4))
    revised = propose(
        r, first, "P2", sale("P1", "P2", k, 3), first.talk["pending"]["digest"]
    )
    _, kind, detail = answer(r, revised, "P1", revised.talk["pending"])
    assert kind == "OFFER_REJECTED" and "minimum resale" in detail["reason"]


def test_cli_versions_replay_and_rejection(tmp_path):
    parser = arguments()
    flags = ["--opportunity-bots", "passive", "withhold", "speculate", "planner"]
    with pytest.raises(SystemExit):
        select_rules(parser, parser.parse_args(["--v4", *flags]))
    rules = select_rules(parser, parser.parse_args(["--v4", "--adaptive", *flags]))
    path = tmp_path / "savers.jsonl"
    game = simulate(16500, rules, ledger=path)
    assert replay(path, rules).states[-1] == game.final
    with pytest.raises(ValueError, match="Manifest"):
        replay(path, upgrade(flatmates()))
