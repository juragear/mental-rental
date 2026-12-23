"""Examples for strategic participation, refusal and mixed-policy replay."""

from copy import deepcopy
from functools import cache
import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.adaptive_seller import (
    FIELDS,
    enable,
    hold,
    lineup,
    observations,
    prediction,
    validate,
)
from mental_rental.bargaining import advance, observe
from mental_rental.ledger import replay
from mental_rental.market_trials import offer_at
from mental_rental.model import read, setup
from mental_rental.profiles import PRESETS
from mental_rental.simulation import play_from, simulate
from mental_rental.table import flatmates

NAMES = ["balanced", "builder", "controller", "broker"]
MODEL = read(PRESETS.with_name("seller-v2.json"))


def rules(mix, edition="--v4"):
    p = arguments()
    return select_rules(
        p, p.parse_args([edition, "--strategies", *NAMES, "--seller-mix", mix])
    )


@cache
def initial():
    r = rules("PPPP")
    samples = []
    play_from(r, setup(r, 32000), samples=samples)
    before, pending = samples[0]
    assert before.sequence == 10
    return r, before, pending


def constant(gain):
    model = deepcopy(MODEL)
    model["weights"] = dict.fromkeys(FIELDS, 0.0)
    model["weights"]["intercept"] = gain
    return model


def test_silence_frees_the_next_speaker_and_does_not_reject_a_buyer():
    r, before, pending = initial()
    q, p, k, _ = offer_at(r, pending)
    snapshot = deepcopy(before)
    pitched = advance(enable(r, [p], constant(0.125)), before)
    assert pitched[0].talk["pending"] == pending.talk["pending"]
    assert pitched[2]["evaluation"]["participation"]["win_change"] == 0.125
    silent = advance(hold(r, [p]), before)
    for gain in (-0.25, 0.0):
        assert advance(enable(r, [p], constant(gain)), before) == silent
    if silent:
        assert silent[1] == "OFFER_CREATED"
        assert silent[0].talk["pending"]["terms"][0]["value"] != k
    assert before == snapshot
    assert advance(enable(r, [q], constant(-1)), pending) == advance(r, pending)


def test_features_only_use_actor_observations_and_direct_negotiations():
    r, s, pending = initial()
    b, p, k, ask = offer_at(r, pending)

    def x(state):
        view = observe(r, state, p)
        return observations(r, view.strategy, b, k, view.months, view.balances, ask)

    original = x(s)
    altered = deepcopy(s)
    a, c = [u for u in s.order if u not in (b, p)]
    altered.players[b].hand, altered.players[a].hand = (
        altered.players[a].hand,
        altered.players[b].hand,
    )
    for deck in altered.decks.values():
        deck.reverse()
    altered.memory["furniture_offers"] = {a: [b, c], b: [a]}
    assert original == x(altered)
    assert set(original) == set(FIELDS)
    altered.memory["furniture_offers"][b].append(p)
    assert x(altered)["offered_to_me"] == 1 and original["offered_to_me"] == 0
    assert -1 <= prediction(MODEL, original) <= 1


def test_selective_filter_does_not_override_other_card_types():
    r = rules("HHHH")
    run = simulate(32000, r)
    items = [
        e["offer"]["terms"][0]["value"]
        for e in run.negotiations
        if e["type"] == "OFFER_CREATED"
    ]
    assert items and all(not r.cards[k].rooms for k in items)
    r, _, pending = initial()
    p, _, _, _ = offer_at(r, pending)
    opt_out = rules("".join("D" if p == "P" + str(i) else "P" for i in range(1, 5)))
    assert advance(opt_out, pending)[1] == "OFFER_REJECTED"
    assert advance(hold(r, [p]), pending)[1] == "COUNTEROFFER_CREATED"


def test_reject_bad_versions_seats_and_coefficients():
    r, _, _ = initial()
    for mix in ("PL", "HHXXX", "DDRP", "ABCD", "APHH", "FFHH", "AAPPF"):
        with pytest.raises(ValueError):
            lineup(r, mix)
        with pytest.raises(SystemExit):
            rules(mix)
    with pytest.raises(ValueError):
        lineup(flatmates(), "LLLL")
    with pytest.raises(ValueError):
        enable(hold(r, ["P1"]), ["P1"], MODEL)
    with pytest.raises(ValueError):
        hold(enable(r, ["P1"], MODEL), ["P1"])
    for seats in (["P3", "P3"], [], ["P9"]):
        with pytest.raises(ValueError):
            hold(r, seats)
    for key, value in [
        ("version", "old"),
        ("training_hash", "x"),
        ("weights", {}),
        ("weights", dict(MODEL["weights"], history=float("inf"))),
    ]:
        with pytest.raises(ValueError):
            validate(dict(MODEL, **{key: value}))


def test_group_pitches_stay_inside_the_declared_group():
    r = rules("AAHH")
    assert r.scenario["planner"]["furniture_partners"] == {"P1": ["P2"], "P2": ["P1"]}
    result = simulate(530000, r)
    proposals = [
        e["offer"]["terms"][0]
        for e in result.negotiations
        if e["type"] == "OFFER_CREATED"
    ]
    furniture = [t for t in proposals if r.cards[t["value"]].rooms]
    assert furniture and all(
        {t["source"], t["target"]} == {"P1", "P2"} for t in furniture
    )
    assert any(not r.cards[t["value"]].rooms for t in proposals)


def test_defector_is_still_invited_until_the_group_changes():
    before, after = rules("AAAH"), rules("AAFH")
    planner = after.scenario["planner"]
    assert (
        planner["furniture_partners"]
        == before.scenario["planner"]["furniture_partners"]
    )
    assert planner["holders"] == ["P3", "P4"]
    assert "P3" in planner["furniture_partners"]["P1"]
    assert "P3" not in rules("AAHH").scenario["planner"]["furniture_partners"]["P1"]


@pytest.mark.parametrize("edition", ["--v4", "--house"])
def test_cli_manifest_tracks_participation_rules(tmp_path, edition):
    r = rules("PHRL", edition)
    path = tmp_path / "trade.jsonl"
    run = simulate(530000, r, ledger=path)
    assert run.final == simulate(530000, r).final == replay(path, r).states[-1]
    with pytest.raises(ValueError):
        replay(path, rules("PHRP", edition))
    plan = r.scenario["planner"]
    assert plan["holders"] == ["P2"]
    assert plan["reciprocity"]["seats"] == ["P3"]
    assert plan["seller_adaptation"]["seats"] == ["P4"]
    assert plan["seller_adaptation"]["model"] == MODEL
