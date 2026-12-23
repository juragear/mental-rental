"""Outstanding rent is opt-in and affects only a v3/v4 household lease."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.commitments import intentions
from mental_rental.engine import check, settle_month
from mental_rental.household import (
    default_rent,
    consent,
    Exchange,
    propose_rent,
    rent_talk,
)
from mental_rental.lease import at_risk, balance, invoice, outstanding, trial
from mental_rental.ledger import replay
from mental_rental.model import setup
from mental_rental.planner import visible, clone, rent_forecast
from mental_rental.simulation import simulate
from mental_rental.table import flatmates, house, table


def ready(r, wallets=(5, 8, 8, 8), month=1, debt=0):
    s = setup(r, 24)
    s.seat = len(s.order)
    s.month = month
    if debt:
        s.memory["outstanding"] = debt
    for p, n in zip(s.order, wallets, strict=True):
        s.players[p].cash = n
    return s


def sign(s, offer):
    for p in s.order:
        if p not in offer.signed:
            offer = consent(s, offer, p)
    return offer


def test_bills_add_only_unpaid_dollars_even_on_consecutive_misses():
    r = outstanding(flatmates())
    s = ready(r)
    for due, missing in [(32, 3), (35, 6), (38, 9), (41, 12)]:
        before, original = s, deepcopy(s)
        s, rows = settle_month(r, s, {})
        assert before == original and before.month == s.month - 1
        assert balance(s) == missing and not s.strikes and s.status == "running"
        assert all(
            t["household_due"] == due and t["household_short"] == missing
            for t in rows.values()
        )
        s.seat = 4
        for p, n in zip(s.order, (5, 8, 8, 8), strict=True):
            s.players[p].cash = n
    assert invoice(r, s) == 44


def test_unanimous_deal_clears_debt_and_moves_the_promised_card_atomically():
    r = outstanding(flatmates())
    s = ready(r, (5, 14, 8, 8), month=2, debt=3)
    before = deepcopy(s)
    a, b, *_ = s.order
    k = s.players[a].hand[0]
    terms = {p: v.cash for p, v in s.players.items()}
    proposal = propose_rent(r, s, a, terms, (Exchange(a, b, k),))
    with pytest.raises(ValueError, match="unanimous"):
        settle_month(r, s, {}, proposal)
    assert s == before
    t, rows = settle_month(r, s, {}, sign(s, proposal))
    assert k in t.players[b].hand and k not in t.players[a].hand
    assert invoice(r, t) == 32 and balance(t) == 0 and s == before
    assert sum(row["paid"] for row in rows.values()) == 35
    assert all(v.cash == 0 for v in t.players.values())


def test_extra_goes_through_the_existing_vote_without_rounding_up_base_shares():
    r = outstanding(flatmates())
    s = ready(r, (9, 9, 9, 9), month=12, debt=3)
    assert set(dict(default_rent(r, s).shares).values()) == {8}
    agreement, talk = rent_talk(r, s)
    assert talk[-1]["gap"] == 3 and talk[-1]["bill"] == 35
    assert sum(talk[-1]["charged"].values()) == 3
    assert all(m["bill"] == 35 for m in talk)
    t, _ = settle_month(r, s, {}, agreement)
    assert t.status == "survived" and t.winner and balance(t) == 0
    with pytest.raises(ValueError, match="Excess"):
        default_rent(r, s, dict.fromkeys(s.order, 1))
    with pytest.raises(ValueError, match="exceed"):
        propose_rent(r, s, s.order[0], dict.fromkeys(s.order, 9))


def test_unpaid_final_dollar_evicts_everyone_even_with_a_high_score():
    base = flatmates()
    r = outstanding(replace(base, config=dict(base.config, victory_target=1)))
    s = ready(r, (8, 8, 8, 8), month=11, debt=1)
    p = s.order[0]
    k = next(k for k in s.decks["opportunities"] if r.cards[k].goal and r.cards[k].vp)
    s.decks["opportunities"].remove(k)
    s.players[p].banked.append(k)
    with pytest.raises(ValueError, match="claim window"):
        settle_month(r, s, {p: k})
    t, _ = settle_month(r, s, {})
    assert t.status == "running" and t.month == 12 and not t.winner
    t.seat = 4
    for v in t.players.values():
        v.cash = 8
    assert not at_risk(r, 11, 0) and at_risk(r, 12, 0)
    end, _ = settle_month(r, t, {})
    assert end.status == "evicted" and not end.winner and balance(end) == 1
    s.players[p].cash += 1
    early, _ = settle_month(r, s, {}, default_rent(r, s, {p: 1}))
    assert early.month == 11 and early.winner == p and early.status == "survived"


def test_underfunded_partial_topup_is_legal_and_reduces_tomorrows_bill():
    r = outstanding(flatmates())
    s = ready(r, (10, 8, 8, 8), month=2, debt=5)
    p = s.order[0]
    t, _ = settle_month(r, s, {}, default_rent(r, s, {p: 2}))
    assert invoice(r, t) == 35
    with pytest.raises(ValueError):
        default_rent(r, s, {p: 3})


@pytest.mark.parametrize("make,limit", [(house, 1), (flatmates, 34)])
def test_edition_topup_rules_for_a_gap_larger_than_the_regular_bill(make, limit):
    r = outstanding(make())
    s = ready(r, (42, 8, 8, 8), month=6, debt=34)
    p = s.order[0]
    assert (
        intentions(r, s.order, {q: 34 if q == p else 0 for q in s.order}, 34)[0]
        == limit
    )
    agreement = default_rent(r, s, {p: limit})
    t, _ = settle_month(r, s, {}, agreement)
    assert balance(t) == 34 - limit
    with pytest.raises(ValueError):
        default_rent(r, s, {p: limit + 1})


def test_no_forecast_aliasing_or_private_cards_in_the_public_balance():
    r = outstanding(flatmates())
    s = ready(r, (8, 8, 8, 8), month=4, debt=2)
    s.memory["hidden"] = {"P1": "secret"}
    p = s.order[0]
    view = visible(s, p)
    assert balance(view) == 2 and "hidden" not in view.memory
    assert all(not v.hand for q, v in view.players.items() if q != p)
    future = clone(view)
    future.players[p].cash += 2
    rent_forecast(r, future, p)
    assert balance(future) == 0 and balance(view) == balance(s) == 2


def test_unsupported_inclusions_and_legacy_misses():
    base = flatmates()
    r = outstanding(base)
    for wrong in (table(), trial(base, "two"), trial(base, "arrears"), r):
        with pytest.raises(ValueError):
            outstanding(wrong)
    with pytest.raises(ValueError):
        trial(r, "one")
    with pytest.raises(ValueError):
        check(base, ready(base, debt=1))
    with pytest.raises(ValueError):
        check(r, ready(r, debt=-1))
    with pytest.raises(ValueError):
        check(r, replace(ready(r), strikes=1))
    t, _ = settle_month(base, ready(base), {})
    assert t.strikes == 1 and invoice(base, t) == 32
    parser = arguments()
    with pytest.raises(SystemExit):
        select_rules(parser, parser.parse_args(["--jobs", "--outstanding"]))


def test_replay_and_controls(tmp_path):
    parser = arguments()
    args = [
        "--v4",
        "--strategies",
        "opportunist",
        "builder",
        "controller",
        "balanced",
        "--seller-mix",
        "PPPP",
    ]
    original = select_rules(parser, parser.parse_args(args))
    r = select_rules(parser, parser.parse_args([*args, "--outstanding"]))
    assert r == outstanding(original) and "lease_trial" not in original.scenario
    path = tmp_path / "game.jsonl"
    g = simulate(610009, r, ledger=path)
    assert [t["household_due"] for t in g.settlements[::4]][7:10] == [32, 34, 32]
    assert replay(path, r).states[-1] == g.final
    with pytest.raises(ValueError):
        replay(path, original)


def test_one_player_can_clear_more_than_the_base_bill_at_the_deadline():
    parser = arguments()
    args = [
        "--v4",
        "--outstanding",
        "--strategies",
        "opportunist",
        "builder",
        "controller",
        "balanced",
        "--seller-mix",
        "PPPP",
    ]
    r = select_rules(parser, parser.parse_args(args))
    s = ready(r, (46, 8, 8, 8), month=12, debt=38)
    offer, talk = rent_talk(r, s)
    reveal = talk[-1]
    p = s.order[0]
    assert reveal["pledges"][p] == reveal["votes"][p] == reveal["charged"][p] == 38
    t, rows = settle_month(r, s, {}, offer)
    assert rows[p]["paid"] == 46 and not balance(t)
    assert t.status == "survived"
