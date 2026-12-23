"""Out-of-sample seller policies, matched controls and offline labels."""

from copy import deepcopy
from dataclasses import replace
from functools import cache

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.bargaining import advance, observe, reprice, sale
from mental_rental.learned_market import enable_buyers, load_model
from mental_rental.learned_seller import (
    FIELDS,
    buy_all,
    enable_sellers,
    load_seller,
    price_limit,
    recommend,
    signals,
    validate_seller,
)
from mental_rental.ledger import replay
from mental_rental.market_trials import offer_at
from mental_rental.model import setup
from mental_rental.pricing_policy import upgrade_pricing
from mental_rental.profiles import assign, PRESETS
from mental_rental.seller_trials import price_trial
from mental_rental.simulation import simulate, play_from
from mental_rental.table import flatmates
from mental_rental.trade_audit import contrast, signature

SEATS = dict(P1="balanced", P2="builder", P3="controller", P4="broker")
MODEL = load_seller(PRESETS.with_name("seller-v1.json"))


@cache
def example():
    r = upgrade_pricing(assign(flatmates(), SEATS))
    r = enable_buyers(r, load_model(PRESETS.with_name("buyer-v3.json")), list(SEATS))
    samples = []
    run = play_from(r, setup(r, 32000), samples=samples)
    return r, run, {b.sequence: (a, b) for a, b in samples}


def fixed(gain):
    model = deepcopy(MODEL)
    for name, head in model["heads"].items():
        head.update(dict.fromkeys(FIELDS, 0.0))
        head["intercept"] = {"sale": gain, "accept": 1.0, "counter": 0.0, "bid": 0.5}[
            name
        ]
    return model


def test_direct_prices_counter_value_and_passing():
    x = [dict.fromkeys(FIELDS, 0.0) for i in range(3)]
    model = fixed(-0.1)
    assert recommend(model, x)[0] == 0
    assert recommend(model, [])[0] == 0
    assert recommend(model, x, [0, 2, 1])[0] == 2
    model["heads"]["counter"]["intercept"] = 1
    ask, menu = recommend(model, x, [0, 3, 2])
    assert ask == 3 and menu[-1]["bid"] == 2 and menu[-1]["expected"] == 2.5
    assert menu[0]["counter"] == 0
    with pytest.raises(ValueError):
        recommend(model, x, [1])


def test_hidden_changes_do_not_change_prices_and_baseline_is_immutable():
    r, _, samples = example()
    before, pending = samples[11]
    q, p, k, price = offer_at(r, pending)
    original = deepcopy(before)
    changed = deepcopy(before)
    a, b = [player for seat, player in changed.players.items() if seat != p][:2]
    a.hand, b.hand = b.hand, a.hand
    for deck in changed.decks.values():
        deck.reverse()
    learned = enable_sellers(r, MODEL, [p], pricing_only=True)
    assert "learned_sellers" not in r.scenario["planner"]
    v, w = [observe(learned, s, p) for s in (before, changed)]
    inputs = signals(r, v.strategy, q, k, v.months, v.balances, price)
    assert set(inputs) == set(FIELDS)
    assert inputs == signals(r, w.strategy, q, k, w.months, w.balances, price)
    terms = sale(p, q, k, price)
    expected = reprice(learned, v, terms, {})
    assert expected and expected == reprice(learned, w, terms, {})
    assert reprice(enable_sellers(r, fixed(-1), [p]), v, terms, {}) is None
    assert reprice(enable_sellers(r, fixed(1), [q]), v, terms, {}) == (terms, {})
    keep = replace(
        r,
        scenario=dict(
            r.scenario, planner=dict(r.scenario["planner"], keep_furniture=p)
        ),
    )
    assert reprice(keep, v, terms, {}) is None
    assert before == original


def test_counters_and_buy_all_controls_are_distinct():
    r, _, samples = example()
    s = samples[11][1]
    original = deepcopy(s)
    buyer, seller, _, _ = offer_at(r, s)
    counter, kind, _ = advance(r, s)
    assert kind == "COUNTEROFFER_CREATED"
    assert advance(buy_all(r, buyer, counter=True), s)[0] == counter
    assert advance(buy_all(r, buyer, counter=False), s)[1] == "OFFER_ACCEPTED"
    for value, answer in [
        (0.2, "OFFER_ACCEPTED"),
        (-0.2, "OFFER_REJECTED"),
        (0.0, "OFFER_REJECTED"),
    ]:
        model = fixed(value)
        learned = enable_sellers(r, model, [seller])
        model["heads"]["sale"]["intercept"] = -value
        _, reply, event = advance(learned, counter)
        assert reply == answer
        assert event["evaluation"]["learned_seller"]["win_change"] == value
    assert s == original
    job = samples[17][1]
    assert advance(
        buy_all(r, job.talk["pending"]["terms"][0]["target"], counter=False), job
    ) == advance(r, job)
    assert advance(enable_sellers(r, MODEL, list(SEATS)), job) == advance(r, job)


def test_learned_seller_trial_and_refusal_after_direct_and_counter():
    r, run, samples = example()
    for seq in (11, 27):
        before, s = samples[seq]
        orig = deepcopy(s)
        branch = price_trial(r, before, s)
        assert branch["prices"][branch["original"] - 1]["reply"] == advance(r, s)[1]
        assert branch["sell"]["final"] != branch["keep"]["final"]
        offer = next(
            e["offer"]
            for e in run.negotiations
            if e["type"] == "TRADE_COMMITTED"
            and e["offer"]["negotiation_id"] == s.talk["pending"]["negotiation_id"]
        )
        row = contrast(r, s, offer, run.final, True)
        assert row["sale_final"] == run.final.hash() != row["refusal_final"]
        assert row["responder"] == row["seller" if seq == 11 else "buyer"]
        assert orig == s
        with pytest.raises(ValueError):
            signature(r, s, dict(offer, negotiation_id="other"))
    with pytest.raises(ValueError):
        price_trial(r, *samples[17])


def test_unsupported_settings_and_model():
    r, _, samples = example()
    assert price_limit(r, (1, 2)) == 0
    for bad in ([], ["P0"], ["P1", "P1"]):
        with pytest.raises(ValueError):
            enable_sellers(r, MODEL, bad)
    with pytest.raises(ValueError):
        enable_sellers(assign(flatmates(), SEATS), MODEL, ["P1"])
    with pytest.raises(ValueError):
        buy_all(r, "P5", counter=False)
    for name, value in (("price", -0.1), ("time", float("nan")), ("hand", 1)):
        model = deepcopy(MODEL)
        model["heads"]["sale"][name] = value
        with pytest.raises(ValueError):
            validate_seller(model)
    for model in (
        dict(MODEL, version="old"),
        dict(MODEL, training_hash="x"),
        dict(MODEL, heads={}),
    ):
        with pytest.raises(ValueError):
            validate_seller(model)
    with pytest.raises(ValueError):
        offer_at(r, samples[17][1])


@pytest.mark.parametrize("edition", ["--house", "--v4"])
@pytest.mark.parametrize("option", [[], ["--pricing-only"]])
def test_replay_seat_model_and_mode_are_pinned(tmp_path, edition, option):
    cli = arguments()
    start = [
        edition,
        "--strategies",
        *SEATS.values(),
        "--buyer-pricing",
        "--ml-buyers",
        *SEATS,
    ]

    def parse(args):
        return select_rules(cli, cli.parse_args(args))

    r = parse(start + ["--ml-sellers", *SEATS] + option)
    path = tmp_path / "sale.jsonl"
    run = simulate(32000, r, ledger=path)
    assert run.final == replay(path, r).states[-1] == simulate(32000, r).final
    if option:
        assert any(
            "learned_seller" in e.get("evaluation", {}) for e in run.negotiations
        )
    with pytest.raises(ValueError):
        replay(path, parse(start))
    for bad in (
        start + ["--pricing-only"],
        start + ["--ml-sellers", "P1", "P1"],
        [edition, "--ml-sellers", "P3"],
    ):
        with pytest.raises(SystemExit):
            parse(bad)
