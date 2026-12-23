"""Matched Open House simulations, information boundaries and independent ledgers."""

from collections import Counter
from copy import deepcopy
from dataclasses import asdict

import pytest

from mental_rental.card_trial import card_trial
from mental_rental.finished_rooms import deal
from mental_rental.open_house import DESIGN, VERSION, options, prepare_house
from mental_rental.open_policy import choose, view
from mental_rental.open_run import TACTICS, bid, month, promise, simulate
from mental_rental.room_rent import resolve
from mental_rental.table import flatmates


SEED = 1610000


@pytest.fixture()
def opening():
    r = prepare_house(card_trial(flatmates(), "open"))
    return r, deal(r, SEED)[0]


def test_same_seed_profiles_design_and_tactics_reproduce_entire_game():
    rules = flatmates()
    original = deepcopy(rules)
    tactics = {"P1": "planner", "P2": "anchor", "P3": "broker", "P4": "host"}
    trace, other = [], []
    result = simulate(rules, SEED, tactics=tactics, trace=trace)
    assert result == simulate(rules, SEED, tactics=tactics, trace=other)
    assert trace == other and rules == original
    first = trace[0]
    assert first["tactics"] == tactics and first["design"] == asdict(DESIGN)
    assert first["version"] == VERSION and first["trial"]["variant"] == "open"
    assert first["seed"] == SEED and first["opening"] == result["opening"]
    assert first["profiles"].keys() == tactics.keys()
    assert simulate(rules, SEED)["opening"] == result["opening"]
    assert simulate(rules, SEED + 1)["opening"] != result["opening"]


@pytest.mark.parametrize("tactics", [{"P9": "host"}, {"P1": "invalid"}])
def test_unknown_seats_or_tactics_leave_no_partial_trace(tactics):
    trace = []
    with pytest.raises(ValueError, match="Unknown strategy or player"):
        simulate(flatmates(), SEED, tactics=tactics, trace=trace)
    assert not trace


@pytest.mark.parametrize("tactic", TACTICS)
def test_turn_choice_uses_only_own_cards_and_public_information(opening, tactic):
    r, s = opening
    p, q, u, v = s.order
    before = s.hash()
    choice = choose(r, s, DESIGN, {p: tactic})
    assert s.hash() == before and choice.move in options(r, s, DESIGN)
    masked = view(s, p)
    assert masked.players[p].hand == s.players[p].hand
    assert all(not masked.players[x].hand for x in [q, u, v])
    assert all(set(deck) == {"?"} for deck in masked.decks.values())
    assert choose(r, masked, DESIGN, {p: tactic}) == choice
    s.players[q].hand, s.players[u].hand = s.players[u].hand, s.players[q].hand
    for deck in s.decks.values():
        deck.reverse()
    assert choose(r, s, DESIGN, {p: tactic}) == choice


def test_anchor_planner_and_host_prefer_different_placements(opening):
    r, s = opening
    assert choose(r, s, DESIGN, {}).move.card == "F24#1"
    for style in ["anchor", "planner"]:
        choice = choose(r, s, DESIGN, {s.active: style})
        assert choice.move.card == "F21#1" and choice.move.room == "R06"
    other, _ = deal(r, SEED + 2)
    assert choose(r, other, DESIGN, {}).move.card == "F45#1"
    host = choose(r, other, DESIGN, {other.active: "host"})
    assert host.move.card == "F20#1" and host.visit.item == "F20#1"
    other.round, other.seat = 2, 4
    with pytest.raises(ValueError, match="No active player"):
        choose(r, other, DESIGN, {})


def test_rent_cover_is_a_budgeted_proposal(opening):
    _, s = opening
    p, q, _, _ = s.order
    equal = dict.fromkeys(s.order, 5)
    assert promise(s, 20, []) == equal
    s.memory["cover"] = [(p, q, 2)]
    assert promise(s, 20, []) == {**equal, p: 7, q: 3}
    s.players[p].cash = 6
    assert promise(s, 20, []) == {**equal, p: 6, q: 4}


@pytest.mark.parametrize(
    "tactic,style,month_num,strikes,expected",
    [
        ("spoiler", "balanced", 2, 1, 0),
        ("normal", "opportunist", 2, 0, 0),
        ("grudge", "opportunist", 2, 0, 5),
        ("spoiler", "balanced", 12, 0, 5),
        ("spoiler", "balanced", 2, 2, 5),
        ("refuse", "balanced", 12, 2, 0),
        ("honest", "opportunist", 2, 0, 5),
        ("bluff", "balanced", 2, 0, 2),
        ("bluff", "balanced", 2, 1, 4),
        ("opportunistic", "balanced", 2, 0, 0),
        ("opportunistic", "balanced", 2, 1, 5),
        ("combo", "balanced", 12, 0, 5),
    ],
)
def test_deny_a_rival_or_protect_the_lease(
    opening, tactic, style, month_num, strikes, expected
):
    _, s = opening
    p, q, *_ = s.order
    s.month, s.strikes = month_num, strikes
    points = dict.fromkeys(s.order, 2)
    points[q] = DESIGN.target
    plan = dict.fromkeys(s.order, 5)
    assert bid(s, p, plan, 20, points, DESIGN, style, tactic, []) == expected


def test_leader_protects_win_and_remembers_only_recent_rent_risk(opening):
    _, s = opening
    p, q, *_ = s.order
    plan = dict.fromkeys(s.order, 5)
    cash = dict.fromkeys(s.order, 8)
    points = {**dict.fromkeys(s.order, 2), p: DESIGN.target}
    args = (s, p, plan, 20, points, DESIGN, "balanced", "spoiler")
    paid = resolve(s.order, cash, 20, plan, plan)
    broken = resolve(s.order, cash, 20, plan, {**plan, q: 3})
    assert bid(*args, []) == 5
    assert bid(*args, [broken, paid]) == 7
    assert bid(*args, [broken, broken]) == 8
    assert bid(*args, [broken, paid, paid]) == 5
    s.month = 12
    assert bid(*args, [broken]) == 7
    for person in s.players.values():
        person.cash = 3
    assert bid(*args, [broken]) == 0


def apply_cash(row, wallets):
    if "action" in row:
        p = row["player"]
        wallets[p] += 8 * (row["action"] == "Work") - row["cost"]
        for x in row["clearance"]:
            wallets[p] -= x["cash"]
            wallets[x["owner"]] += x["cash"]
        if v := row["visit"]:
            wallets[p] += v["payout"] - v["host_cash"] - v["fee"]
            wallets[v["host"]] += v["fee"] + v["host_cash"]
    elif row["event"] == "TRADE_COMMITTED":
        wallets[row["buyer"]] -= row["amount"]
        wallets[row["seller"]] += row["amount"]
    else:
        return
    assert wallets == row["state"]["cash"] and min(wallets.values()) >= 0


@pytest.mark.parametrize("strategy", ["normal", "solo", "hold", "combo", "refuse"])
def test_recompute_every_wallet_from_turns_prices_and_reveals(strategy):
    log = []
    seats = ["P1", "P2", "P3", "P4"]
    tactics = dict.fromkeys(seats, strategy)
    result = simulate(flatmates(), SEED, tactics=tactics, trace=log)
    wallets = dict.fromkeys(seats, 8)
    paid, strikes, trades = 0, 0, 0
    assert len(log) == result["months"] + 1
    for i, record in enumerate(log[1:], 1):
        assert record["month"] == i
        assert sum("action" in x for x in record["events"]) == 8
        for row in record["events"]:
            apply_cash(row, wallets)
            trades += row.get("event") == "TRADE_COMMITTED"
        bill = record["bill"]
        assert sum(bill["paid"].values()) + bill["short"] == bill["rent"]
        for p, amount in bill["paid"].items():
            assert 0 <= amount <= bill["bids"][p] <= wallets[p]
            wallets[p] -= amount
            paid += amount
        strikes += bool(bill["short"])
        assert wallets == record["state"]["cash"]
        assert record["state"]["strikes"] == strikes
    assert result["paid"] == paid == sum(result["cost" + p] for p in seats)
    assert result["cash"] == sum(wallets.values())
    assert result["strikes"] == strikes
    assert result.get("trades", 0) == trades
    assert result["winner"] == (log[-1]["state"]["winner"] or "-")
    assert result["seen"] == 65 - log[-1]["state"]["left"]
    if strategy == "normal":
        assert trades > 0 and result["guest"] > 0 and result["swaps"] > 0
    if strategy in ("solo", "hold", "combo"):
        assert trades == 0
    if strategy == "solo":
        assert not result.get("guest") and not result.get("consent")
    if strategy == "refuse":
        assert result["months"] == strikes == 3 and result["winner"] == "-"


def test_month_rejects_unaccounted_cash(opening):
    rules, s = opening
    s.players[s.active].cash += 1
    with pytest.raises(ValueError, match="Unbalanced household cash"):
        month(rules, s, DESIGN, {}, [], Counter(), None)
