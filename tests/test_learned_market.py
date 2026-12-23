"""Direct buying, paired continuations and privacy across the two tabletop adapters."""

from copy import deepcopy
from dataclasses import replace
from functools import lru_cache

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.bargaining import advance, observe
from mental_rental.engine import check
from mental_rental.learned_market import (
    FIELDS,
    VERSION,
    enable_buyers,
    features,
    load_model,
    predict,
)
from mental_rental.ledger import replay
from mental_rental.market_trials import collect, continue_offer, offer_at, requote
from mental_rental.model import setup
from mental_rental.pricing_policy import upgrade_pricing
from mental_rental.profiles import assign, PRESETS
from mental_rental.simulation import play_from, simulate
from mental_rental.table import flatmates, house

SEATS = dict(P1="builder", P2="balanced", P3="controller", P4="broker")


@lru_cache
def game(make, seed):
    r = upgrade_pricing(assign(make(), SEATS))
    samples = []
    run = play_from(r, setup(r, seed), samples=samples)
    return r, run, {pending.sequence: (before, pending) for before, pending in samples}


@pytest.mark.parametrize(
    ("make", "seed", "seq", "rent", "take"),
    [
        (flatmates, 17003, 8, False, True),
        (flatmates, 17003, 18, False, False),
        (flatmates, 17007, 201, True, True),
        (flatmates, 17015, 56, True, False),
        (house, 17003, 14, False, False),
        (house, 17003, 32, True, False),
        (house, 17003, 51, False, True),
        (house, 17004, 136, True, True),
    ],
)
def test_forcing_natural_response_preserves_all_later_decisions(
    make, seed, seq, rent, take
):
    r, run, samples = game(make, seed)
    before, pending = samples[seq]
    original = deepcopy(pending)
    assert (pending.active is None) == rent
    assert advance(r, pending)[1] == ("OFFER_ACCEPTED" if take else "OFFER_REJECTED")
    assert continue_offer(r, pending, take) == run.final
    other = continue_offer(r, pending, not take)
    assert pending == original
    check(r, other)
    buyer, _, _, price = offer_at(r, pending)
    assert requote(r, before, pending, price) == pending
    with pytest.raises(ValueError):
        requote(r, before, pending, before.players[buyer].cash + 1)
    with pytest.raises(ValueError):
        offer_at(r, before)


def fixed(lift):
    return dict(
        version=VERSION,
        intercept=lift,
        weights=dict.fromkeys(FIELDS, 0.0),
        training_hash="0" * 64,
    )


def test_v3_model_no_longer_buys_a_dearer_copy_after_passing_on_the_same_offer():
    # Previously the buyer passed at $1 and $2, then accepted at $3.
    seats = dict(P1="builder", P2="controller", P3="balanced", P4="opportunist")
    base = upgrade_pricing(assign(flatmates(), seats))
    samples = []
    play_from(base, setup(base, 28023), samples=samples)
    before, pending = next((a, b) for a, b in samples if b.sequence == 211)
    buyer = offer_at(base, pending)[0]
    model = load_model(PRESETS.with_name("buyer-v3.json"))
    learned = enable_buyers(base, model, [buyer])
    values = []
    for price in range(1, before.players[buyer].cash + 1):
        revised = requote(base, before, pending, price)
        values.append(predict(model, inputs(learned, revised)))
    assert len(values) >= 3 and values == sorted(values, reverse=True)


def test_money_units_do_not_affect_prediction_inputs():
    r, _, samples = game(flatmates, 17003)
    _, s = samples[8]
    buyer, seller, k, price = offer_at(r, s)
    v = observe(r, s, buyer)
    card = replace(r.cards[k], price=r.cards[k].price * 10)
    config = dict(r.config, work_wage=r.config["work_wage"] * 10)
    scaled = replace(r, config=config, cards={**r.cards, k: card})
    wallets = {p: (10 * cash, 10 * rent) for p, (cash, rent) in v.balances.items()}
    assert features(
        scaled, v.strategy, seller, k, price * 10, v.months, wallets
    ) == inputs(r, s)


def inputs(r, s):
    buyer, seller, k, price = offer_at(r, s)
    view = observe(r, s, buyer)
    return features(r, view.strategy, seller, k, price, view.months, view.balances)


def test_no_hidden_hands_profiles_order_or_future_draws_in_prediction():
    r, _, samples = game(flatmates, 17003)
    _, s = samples[8]
    expected = inputs(r, s)
    changed = deepcopy(s)
    a, b = changed.players["P2"], changed.players["P3"]
    a.hand, b.hand = b.hand, a.hand
    for deck in changed.decks.values():
        deck.reverse()
    changed.talk["candidates"] = 0
    changed.memory["purchases"] = {"P3": {"F07#1": 2}}
    changed_r = upgrade_pricing(
        assign(flatmates(), dict.fromkeys(SEATS, "opportunist"))
    )
    assert inputs(changed_r, changed) == expected
    assert set(expected) == set(FIELDS)
    assert expected["alternative"] > 0
    assert all(isinstance(v, float) for v in expected.values())


def test_model_can_flip_either_choice_and_zero_preserves_the_original_reply():
    r, _, samples = game(flatmates, 17003)
    for seq, original in ((8, True), (18, False)):
        _, s = samples[seq]
        buyer = offer_at(r, s)[0]
        before = deepcopy(s)
        for value in (-0.1, 0.0, 0.1):
            learned = enable_buyers(r, fixed(value), [buyer])
            _, kind, detail = advance(learned, s)
            ev = detail["evaluation"]["learned"]
            assert ev["baseline_accept"] == original
            assert ev["win_change"] == value and ev["inputs"] == inputs(r, s)
            assert (kind == "OFFER_ACCEPTED") == (value > 0 if value else original)
        assert s == before


def test_nonbuyer_and_negotiated_counter_and_other_decks_unchanged():
    r, _, samples = game(flatmates, 17003)
    learned = enable_buyers(r, fixed(0.5), list(SEATS))
    first = samples[8][1]
    bystander = enable_buyers(r, fixed(-0.5), ["P3"])
    assert advance(r, first) == advance(bystander, first)
    seen = set()
    for _, s in samples.values():
        baseline = advance(r, s)
        if baseline[1] == "COUNTEROFFER_CREATED":
            seen.add("counter")
        elif not r.cards[s.talk["pending"]["terms"][0]["value"]].rooms:
            seen.add("other")
        else:
            continue
        assert baseline == advance(learned, s)
    assert seen == {"counter", "other"}


def test_no_untrusted_or_unversioned_inputs(tmp_path):
    r, _, samples = game(flatmates, 17003)
    _, s = samples[8]
    for seats in ([], ["P5"], ["P1", "P1"]):
        with pytest.raises(ValueError):
            enable_buyers(r, fixed(0), seats)
    with pytest.raises(ValueError):
        enable_buyers(flatmates(), fixed(0), ["P1"])
    for bad in (
        {"intercept": True},
        {"version": "v0"},
        {"training_hash": ""},
        {"weights": {}},
        {"intercept": float("inf")},
        {"weights": dict(fixed(0)["weights"], seller_id=1)},
    ):
        with pytest.raises(ValueError):
            enable_buyers(r, dict(fixed(0), **bad), ["P1"])
    with pytest.raises(ValueError):
        predict(fixed(0), dict(inputs(r, s), buyer_name="broker"))
    with pytest.raises(ValueError):
        collect(enable_buyers(r, fixed(0), ["P1"]), 17)
    with pytest.raises(ValueError):
        requote(r, replace(samples[8][0], month=2), s, 1)
    bad_file = tmp_path / "malformed.json"
    bad_file.write_text('{"version":"first","version":"second"}')
    with pytest.raises(ValueError):
        load_model(bad_file)


@pytest.mark.parametrize(
    ("edition", "version"),
    [("--v4", "buyer-v3"), ("--v4", "buyer-v2"), ("--house", "buyer-v1")],
)
def test_cli_replay_pins_seats_and_full_numeric_model(tmp_path, edition, version):
    cli = arguments()
    base = [edition, "--strategies", *SEATS.values(), "--buyer-pricing"]
    args = base + ["--ml-buyers", "P1", "P3"]
    if version != "buyer-v3":
        args.extend(["--buyer-model", version])
    r = select_rules(cli, cli.parse_args(args))
    cfg = r.scenario["planner"]["learned_buyers"]
    assert cfg["seats"] == ["P1", "P3"]
    assert cfg["model"] == load_model(PRESETS.with_name(version + ".json"))
    path = tmp_path / "ml.jsonl"
    run = simulate(17003, r, ledger=path)
    assert run.final == simulate(17003, r).final == replay(path, r).states[-1]
    assert any("learned" in e.get("evaluation", {}) for e in run.negotiations)
    with pytest.raises(ValueError):
        replay(path, select_rules(cli, cli.parse_args(base)))
    for bad in (
        [edition, "--ml-buyers", "P1"],
        base + ["--ml-buyers", "P2", "P2"],
        base + ["--buyer-model", version],
    ):
        with pytest.raises(SystemExit):
            select_rules(cli, cli.parse_args(bad))
