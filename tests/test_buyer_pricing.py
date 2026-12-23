"""Buyer-aware asks respond to visible opportunities, independent of seat labels."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.bargaining import evaluate, observe, quote, sale
from mental_rental.engine import check
from mental_rental.ledger import replay
from mental_rental.model import setup
from mental_rental.negotiation import propose
from mental_rental.pricing_policy import (
    enabled,
    forecast,
    split_surplus,
    upgrade_pricing,
)
from mental_rental.profiles import assign
from mental_rental.simulation import simulate
from mental_rental.table import flatmates, house

SEATS = dict(P1="broker", P2="builder", P3="saver", P4="controller")
PANS = "F12#1"


def take(s, key):
    piles = [*s.decks.values(), *(v.hand for v in s.players.values())]
    next(pile for pile in piles if key in pile).remove(key)
    return key


def position(make=flatmates):
    r = assign(make(), SEATS)
    s = setup(r, 12)
    for key in (PANS, "F07#1", "O04#1"):
        s.players["P1"].hand.append(take(s, key))
    s.players["P2"].cash = 16
    check(r, s)
    return r, upgrade_pricing(r), s


def ask(r, s):
    return quote(r, observe(r, s, "P1"), PANS, "P2", s.players["P2"].cash, 8)


def price_detail(r, s, price):
    return evaluate(r, observe(r, s, "P1"), "P1", PANS, price, "P2")["buyer_use"]


def test_rounding_and_reputation_cannot_destroy_both_sides_price_bounds():
    assert split_surplus(1, 5, 6) == 3
    assert split_surplus(1.2, 5, 6, -4) == 2
    assert split_surplus(1, 5, 2, 4) == 2
    for inputs in ((1.2, 1.9, 6), (1, 5, 0), (0, 0.9, 7), (3, 2, 8)):
        assert split_surplus(*inputs) == 0


@pytest.mark.parametrize(("make", "extra"), [(house, 2), (flatmates, 1)])
def test_price_uses_this_editions_incremental_shift_and_strict_control(make, extra):
    _, r, s = position(make)
    before = deepcopy(s)
    free = price_detail(r, s, 2)
    original = ask(r, s)
    assert s == before
    assert free["room"] == "R05" and free["extra_income"] == extra
    s.installed[take(s, "F12#2")] = ("P3", "R05")
    check(r, s)
    tied = price_detail(r, s, 2)
    assert tied["extra_income"] == 0
    assert free["value"] == pytest.approx(tied["value"] + extra)
    assert 0 < ask(r, s) <= original
    if make is house:
        assert ask(r, s) < original


def test_already_has_better_work_and_full_private_room():
    _, r, s = position()
    s.installed[take(s, "F44#1")] = ("P2", "R08")
    s.installed[take(s, "F05#1")] = ("P2", s.players["P2"].room)
    check(r, s)
    assert price_detail(r, s, 2)["extra_income"] == 0
    v = observe(r, s, "P1")
    assert quote(r, v, "F07#1", "P2", 16, 8) == 0
    assert forecast(r, v.strategy.board, "P2", "F07#1", 2, 2, 1) is None


def test_reprice_after_payment_changes_shifts_and_respect_final_action():
    _, r, s = position()
    s.month = r.config["lease_months"]
    s.players["P2"].cash = 11
    first, higher = price_detail(r, s, 1), price_detail(r, s, 2)
    assert first["shifts_needed"] == 0 and first["extra_income"] == 1
    assert higher["shifts_needed"] == 1 and higher["extra_income"] == 0
    assert higher["surplus"] == pytest.approx(first["surplus"] - 2)
    s.spent_keys.append("R05")
    assert price_detail(r, s, 1)["extra_income"] == 0
    s.actions["P2"] = 1
    assert ask(r, s) <= 1
    s.players["P2"].cash = 10
    assert ask(r, s) == 0
    s.players["P2"].cash = 16
    s.actions["P2"] = 0
    assert ask(r, s) == 0


def test_discount_expires_before_next_installation_and_no_spending_rent():
    _, r, s = position()
    s.active_events.append(take(s, "O07#1"))
    b = observe(r, s, "P1").strategy.board
    assert forecast(r, b, "P2", PANS, 2, 2, 1).setup < r.cards[PANS].price
    assert forecast(r, b, "P2", PANS, 0, 2, 1).setup == r.cards[PANS].price
    assert forecast(r, b, "P2", PANS, 2, 2, 9) is None
    s.players["P2"].cash = s.players["P2"].rent
    assert ask(r, s) == 0


def test_buyer_name_hidden_cards_and_future_draws_do_not_affect_assessment():
    _, r, s = position()
    before = observe(r, s, "P1")
    changed = upgrade_pricing(assign(flatmates(), dict(SEATS, P2="balanced")))
    a, b = s.players["P2"], s.players["P3"]
    a.hand, b.hand = b.hand, a.hand
    for cards in s.decks.values():
        cards.reverse()
    assert observe(changed, s, "P1") == before
    s.installed[take(s, "F05#1")] = ("P2", s.players["P2"].room)
    check(r, s)
    target = replace(
        r, config=dict(r.config, victory_target=r.cards[PANS].vp + r.cards["F05#1"].vp)
    )
    assert not price_detail(r, s, 2)["finish_risk"]
    assert price_detail(target, s, 2)["finish_risk"]
    assert evaluate(target, observe(target, s, "P1"), "P1", PANS, 2, "P2")["delta"] < 0


def test_buyer_and_opportunity_valuations_have_no_pricing_change():
    old, new, s = position()
    pending = propose(old, s, "P1", sale("P1", "P2", PANS, 2))

    def decisions(r):
        buyer = evaluate(r, observe(r, pending, "P2"), "P1", PANS, 2)
        seller = evaluate(r, observe(r, s, "P1"), "P1", "O04#1", 2, "P2")
        return buyer, seller

    assert decisions(old) == decisions(new)
    assert not enabled(old) and enabled(new)
    assert new.scenario["planner"]["profiles"] == old.scenario["planner"]["profiles"]


@pytest.mark.parametrize("edition", ["--house", "--v4"])
def test_replay_requires_matching_pricing_version(edition, tmp_path):
    cli = arguments()
    args = [edition, "--strategies", *SEATS.values()]
    r = select_rules(cli, cli.parse_args([*args, "--buyer-pricing"]))
    old = select_rules(cli, cli.parse_args(args))
    path = tmp_path / "game.jsonl"
    run = simulate(17003, r, ledger=path)
    assert replay(path, r).states[-1] == run.final
    with pytest.raises(ValueError):
        replay(path, old)


def test_reject_unknown_or_incompatible_policy():
    with pytest.raises(ValueError):
        upgrade_pricing(flatmates())
    cli = arguments()
    with pytest.raises(SystemExit):
        select_rules(cli, cli.parse_args(["--v4", "--buyer-pricing"]))
    old, _, _ = position()
    old.scenario["planner"]["furniture_pricing"] = "made-up"
    with pytest.raises(ValueError):
        enabled(old)
    with pytest.raises(ValueError):
        upgrade_pricing(old)
