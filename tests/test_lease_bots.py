"""Adaptive bots reason from public rent histories and their own scoring chances."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.commitments import ballot
from mental_rental.lease_bots import projected_cover
from mental_rental.model import Rules, State, setup
from mental_rental.social import upgrade
from mental_rental.table import flatmates


@pytest.fixture
def r() -> Rules:
    return upgrade(flatmates())


def wallets(r: Rules, cash: tuple[int, ...]) -> State:
    s = setup(r, 12)
    s.order = sorted(s.order)
    for q, n in zip(s.order, cash, strict=True):
        s.players[q].cash = n
    return s


def test_help_history_and_strikes_change_estimate(r):
    s = wallets(r, (3, 14, 8, 8))
    assert projected_cover(r, s, "P1", 5) == (3, 0)
    s.memory["record"] = {"P2": [3, 0, 0]}
    assert projected_cover(r, s, "P1", 5) == (5, 0)
    s.memory["record"] = {"P2": [0, 2, 0]}
    assert projected_cover(r, s, "P1", 5) == (1, 0)
    s.strikes = 2
    assert projected_cover(r, s, "P1", 5) == (3, 0)
    s.memory["record"]["P1"] = [0, 3, 4]
    assert projected_cover(r, s, "P1", 5) == (2, 0)


def test_no_opponent_strategy_or_hidden_info_and_no_mutation(r):
    s = wallets(r, (3, 14, 8, 8))
    before = deepcopy(s)
    expected = projected_cover(r, s, "P1", 5)
    assert s == before
    r.scenario["agents"] = {"P2": "freeloader"}
    s.players["P2"].hand.clear()
    s.decks["opportunities"].reverse()
    s.streams.seed += 17
    assert projected_cover(r, s, "P1", 5) == expected


def test_own_persona_and_remaining_cash_bound_risk(r):
    s = wallets(r, (13, 3, 8, 8))
    assert projected_cover(r, s, "P1", 5) == (5, 5)
    r.scenario["agents"] = {"P1": "leech"}
    assert projected_cover(r, s, "P1", 5) == (0, 0)
    s.strikes = 2
    assert projected_cover(r, s, "P1", 5) == (5, 5)
    s.players["P1"].cash -= 1
    assert projected_cover(r, s, "P1", 5) == (4, 0)
    assert projected_cover(r, s, "P1", 0) == (0, 0)


def test_secret_vote_protects_against_known_defection_only_on_last_strike(r):
    s = wallets(r, (11, 11, 5, 8))
    spare = dict(P1=3, P2=3, P3=0, P4=0)
    s.strikes = 2
    assert ballot(r, s, spare, 3)["votes"]["P1"] == 2
    s.memory["record"] = {"P2": [0, 1, 0]}
    result = ballot(r, s, spare, 3)
    assert result["pledges"]["P1"] == 2 and result["votes"]["P1"] == 3
    assert sum(result["charged"].values()) == 3
    assert ballot(flatmates(), s, spare, 3)["votes"]["P1"] == 2
    s.strikes = 0
    assert ballot(r, s, spare, 3)["votes"]["P1"] == 2


def test_delays_a_rival_finish_only_if_another_month_can_be_played(r):
    r = replace(r, config=dict(r.config, victory_target=3))
    s = wallets(r, (9, 7, 8, 8))
    card = "O04#1"
    zones = [s.decks["opportunities"], *(v.hand for v in s.players.values())]
    next(z for z in zones if card in z).remove(card)
    s.players["P2"].banked.append(card)
    spare = dict(P1=1, P2=0, P3=0, P4=0)
    assert ballot(r, s, spare, 1)["broken"] == ["P1"]
    s.strikes = 2
    assert ballot(r, s, spare, 1)["broken"] == []
    s.month = 12
    s.strikes = 0
    assert ballot(r, s, spare, 1)["broken"] == []


def test_leech_pays_to_cash_in_a_winning_goal_only_if_already_held(r):
    r = replace(r, config=dict(r.config, victory_target=4))
    r.scenario["agents"] = {"P1": "leech"}
    s = wallets(r, (9, 7, 8, 8))
    spare = dict(P1=1, P2=0, P3=0, P4=0)
    for k in ["O04#1", "F41#1"]:
        zones = [s.decks[r.cards[k].deck], *(v.hand for v in s.players.values())]
        next(z for z in zones if k in z).remove(k)
    s.players["P1"].hand.append("O04#1")
    s.installed["F41#1"] = ("P1", "R08")
    assert ballot(r, s, spare, 1)["votes"]["P1"] == 1
    s.memory["arrivals"] = ["O04#1"]
    assert ballot(r, s, spare, 1)["votes"]["P1"] == 0


def test_planner_stages_uncertainty_without_changing_legacy_forecast(r):
    from mental_rental.planner import rent_forecast, visible

    s = wallets(r, (3, 14, 8, 8))
    s.memory["record"] = {"P2": [0, 2, 0]}
    view = visible(s, "P1")
    rent_forecast(r, view, "P1")
    assert view.strikes == 1
    legacy = visible(s, "P1")
    rent_forecast(flatmates(), legacy, "P1")
    assert legacy.strikes == s.strikes == 0
    assert s.players["P1"].cash == 3
