"""Optional counterstrategies preserve common rules, hidden hands and atomic settlement."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.bargaining import observe, record_trade, advance
from mental_rental.ledger import replay
from mental_rental.market_trials import offer_at
from mental_rental.model import setup
from mental_rental.social_stress import experiment, approach, paused
from mental_rental.simulation import simulate, play_from


def base(edition="--v4", mix="PPPP"):
    parser = arguments()
    return select_rules(
        parser,
        parser.parse_args(
            [
                edition,
                "--strategies",
                "balanced",
                "builder",
                "controller",
                "broker",
                "--seller-mix",
                mix,
            ]
        ),
    )


def sample(r):
    pairs = []
    play_from(r, setup(r, 32000), samples=pairs)
    return pairs[0]


@pytest.mark.parametrize("market", ["careful", "exchange"])
def test_learning_requires_a_commit_and_only_participants_see_it(market):
    r = experiment(base(), market)
    before, pending = sample(r)
    buyer, seller, _, _ = offer_at(r, pending)
    other = next(p for p in before.order if p not in (buyer, seller))
    current = pending
    for _ in range(3):
        assert "cash_exchanges" not in current.memory
        old = current.talk["pending"]
        out, kind, _ = advance(r, current)
        record_trade(r, out, kind, out.talk.get("pending", old))
        current = out
        if kind == "TRADE_COMMITTED":
            break
    assert kind == "TRADE_COMMITTED"
    view = observe(r, out, seller).strategy
    assert view.cash_exchanges == ((buyer, 1),)
    assert observe(r, out, buyer).strategy.cash_exchanges == ((seller, -1),)
    assert not observe(r, out, other).strategy.cash_exchanges
    assert not approach(r, view, buyer)
    assert approach(r, view, other) == (market == "exchange")
    assert approach(r, observe(r, out, buyer).strategy, seller)
    assert approach(r, replace(view, cash_exchanges=((buyer, 0),)), buyer)
    assert (
        before.memory.get("cash_exchanges")
        == pending.memory.get("cash_exchanges")
        is None
    )


@pytest.mark.parametrize("attack,start,end", [("exit", 7, 12), ("return", 5, 8)])
def test_pause_is_personal_and_month_boundaries_are_inclusive(attack, start, end):
    r = experiment(base(), "exchange", attack, "P3")
    for m in range(1, 13):
        assert paused(r, "P3", 13 - m) == (start <= m <= end)
        assert not paused(r, "P1", 13 - m)


@pytest.mark.parametrize("edition", ["--v4", "--house"])
def test_bluff_is_binding_and_cannot_be_repeated_per_partner(tmp_path, edition):
    original = base(edition)
    backup = deepcopy(original)
    r = experiment(original, "offer", "bluff", "P1")
    path = tmp_path / "game.jsonl"
    run = simulate(610012, r, ledger=path)
    assert original == backup and r.config == original.config
    assert run.final == replay(path, r).states[-1]
    pitches = [e for e in run.negotiations if e.get("evaluation", {}).get("firm")]
    assert pitches
    partners = [e["offer"]["terms"][0]["target"] for e in pitches]
    assert len(partners) == len(set(partners)) <= 3
    for e in run.negotiations:
        card = e["offer"]["terms"][0]
        if (
            card["source"] == "P1"
            and r.cards[card["value"]].rooms
            and e["type"] == "TRADE_COMMITTED"
        ):
            assert e["offer"]["revision"] == 1
    with pytest.raises(ValueError):
        replay(path, original)


def test_unsupported_seats_attacks_and_overlapping_models():
    r = base()
    for args in (
        ("other",),
        ("open", "unknown", "P1"),
        ("open", "hold", "P5"),
        ("open", "none", "P4"),
        ("offer", "exit", ""),
    ):
        with pytest.raises(ValueError):
            experiment(r, *args)
    for prior in (base(mix="PHPP"), base(mix="RPPP"), experiment(r, "careful")):
        with pytest.raises(ValueError):
            experiment(prior, "open")


def test_unconditional_buyer_accepts_without_haggling_even_after_skipped_sale():
    r = base()
    _, s = sample(r)
    b, p, _, _ = offer_at(r, s)
    assert advance(r, s)[1] == "COUNTEROFFER_CREATED"
    assert advance(experiment(r, "careful", "buy", b), s)[1] == "OFFER_ACCEPTED"
    assert advance(experiment(r, "careful", "buy", p), s)[1] == "COUNTEROFFER_CREATED"
