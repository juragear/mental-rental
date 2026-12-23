"""Strategy preferences apply to one simultaneous rent vote, using public evidence."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.commitments import Choice, strategic_vote
from mental_rental.engine import settle_month
from mental_rental.household import rent_talk
from mental_rental.model import setup
from mental_rental.profiles import assign
from mental_rental.social import favour
from mental_rental.table import flatmates, house


def meeting(r, amounts):
    state = setup(r, 12)
    state.seat = len(state.order)
    state.order.sort()
    state.round = r.config["rounds_per_month"]
    state.actions = dict.fromkeys(state.order, 0)
    for p, cash in zip(state.order, amounts, strict=True):
        player = state.players[p]
        player.cash = cash
        for key in player.hand:
            state.decks[r.cards[key].deck].append(key)
        player.hand = []
    return state


def reveal(r, s):
    _, lines = rent_talk(r, s)
    assert lines[-2]["kind"] == "sealed"
    assert not {"votes", "reasons", "broken"}.intersection(lines[-2])
    assert lines[-1]["kind"] == "reveal"
    return lines[-1]


def test_same_promises_different_tradeoffs_then_reciprocity():
    base = flatmates()
    s = meeting(base, (10, 6, 8, 8))
    broker = assign(base, {"P1": "broker"})
    selfish = assign(base, {"P1": "opportunist"})
    pay, keep = reveal(broker, s), reveal(selfish, s)
    assert pay["pledges"] == keep["pledges"]
    assert pay["charged"]["P1"] == 2
    assert keep["broken"] == ["P1"] and keep["short"] == 2
    favour(s, "P1", "P2", 3)
    assert reveal(selfish, s)["charged"]["P1"] == 2


def test_open_rescue_costs_only_the_clockwise_charge():
    r = assign(flatmates(), {"P1": "broker"})
    s = meeting(r, (11, 5, 11, 8))
    s.strikes = r.config["eviction_strikes"] - 1
    assert reveal(r, s)["votes"]["P1"] == 2
    s.memory["record"] = {"P3": [0, 1, 0]}
    vote = reveal(r, s)
    assert vote["pledges"]["P1"] == 2 and vote["votes"]["P1"] == 3
    assert sum(vote["charged"].values()) == 3
    s.month += 1
    vote = reveal(r, s)
    assert vote["votes"]["P1"] == 3 and vote["charged"]["P1"] == 1


def test_legacy_cap_limits_backups_and_useless_payments():
    r = assign(house(), {"P1": "balanced"})
    s = meeting(r, (11, 6, 11, 8))
    s.strikes = r.config["eviction_strikes"] - 1
    s.memory["record"] = {"P3": [0, 1, 0]}
    assert reveal(r, s)["votes"]["P1"] == r.scenario["secret"]["cap"] == 1
    s.players["P3"].cash = 8
    assert reveal(r, s)["votes"]["P1"] == 0


def test_skip_the_goal_window_to_block_a_finish_unless_eviction():
    r = assign(flatmates(), {"P1": "broker"})
    r = replace(r, config=dict(r.config, victory_target=3))
    s = meeting(r, (9, 7, 8, 8))
    s.decks["opportunities"].remove("O04#1")
    s.players["P2"].banked.append("O04#1")
    assert reveal(r, s)["votes"]["P1"] == 0
    s.strikes = r.config["eviction_strikes"] - 1
    assert reveal(r, s)["votes"]["P1"] == 1


def test_only_eligible_claims_swing_the_vote():
    r = assign(flatmates(), {"P1": "opportunist"})
    r = replace(r, config=dict(r.config, victory_target=4))
    s = meeting(r, (10, 6, 8, 8))
    s.decks["opportunities"].remove("O04#1")
    s.players["P1"].hand.append("O04#1")
    s.decks["furnishings"].remove("F41#1")
    s.installed["F41#1"] = ("P1", "R08")
    assert reveal(r, s)["votes"]["P1"] == 2
    s.memory["arrivals"] = ["O04#1"]
    assert reveal(r, s)["votes"]["P1"] == 0


def test_final_cash_tiebreak_depends_on_who_pays():
    r = assign(flatmates(), {"P1": "broker"})
    s = meeting(r, (10, 7, 10, 8))
    s.month = r.config["lease_months"]
    agreement, lines = rent_talk(r, s)
    assert lines[-1]["broken"] == ["P1"]
    assert lines[-1]["charged"]["P3"] == 1
    final, _ = settle_month(r, s, {}, agreement, ("P1",))
    assert final.winner == "P1"
    r.scenario["secret"]["honour"] = True
    paid, _ = rent_talk(r, s)
    final, _ = settle_month(r, s, {}, paid)
    assert final.winner == "P3"


def test_other_hands_votes_and_strategy_dont_leak():
    r = assign(flatmates(), {"P1": "balanced", "P3": "broker"})
    s = meeting(r, (12, 4, 12, 8))
    before = deepcopy(s)
    first = reveal(r, s)
    assert s == before
    other = assign(flatmates(), {"P1": "balanced", "P3": "opportunist"})
    s.players["P3"].hand.append(s.decks["opportunities"].pop())
    s.decks["furnishings"].reverse()
    s.streams.seed += 1
    second = reveal(other, s)
    assert first["pledges"] == second["pledges"]
    assert first["votes"]["P3"] != second["votes"]["P3"]
    for key in ("votes", "reasons"):
        assert first[key]["P1"] == second[key]["P1"]


def test_strategy_needs_public_promises():
    r = assign(flatmates(), {"P1": "balanced"})
    s = meeting(r, (11, 5, 8, 8))
    with pytest.raises(ValueError, match="public pledges"):
        strategic_vote(r, s, "P1", Choice(3, 3, 3, False, False, 0), ("P2",))
