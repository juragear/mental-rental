"""Cross-edition profiles, visibility, negotiated value and replay provenance."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.bargaining import observe, search, sale, evaluate, quote
from mental_rental.engine import legal_actions, score, check
from mental_rental.ledger import replay
from mental_rental.model import read, setup
from mental_rental.negotiation import propose
from mental_rental.opportunity_bots import strategies
from mental_rental.planner import plan
from mental_rental.profiles import assign, weights, PRESETS
from mental_rental.simulation import simulate
from mental_rental.social import upgrade
from mental_rental.strategy import preferences, utility
from mental_rental.strategy_market import learn
from mental_rental.table import flatmates, house, table

SEATS = dict(P1="broker", P2="saver", P3="builder", P4="controller")


def test_preferences_are_rule_free_and_require_valid_dimensions():
    safe, ambitious = preferences({"safety": 2}), preferences({"progress": 2})
    assert (
        utility(safe, progress=1, safety=-1)
        < 0
        < utility(ambitious, progress=1, safety=-1)
    )
    for changes in [{"R06": 1}, {"cash": -1}, {"cash": True}, {"trust": float("nan")}]:
        with pytest.raises(ValueError):
            preferences(changes)


@pytest.mark.parametrize("make", [flatmates, house])
def test_same_profiles_get_identical_choices_and_opening_across_styles(make):
    base = make()
    parent = deepcopy(base)
    original = setup(base, 14)
    for name in read(PRESETS):
        r = assign(base, {p: name for p in SEATS})
        state = setup(r, 14)
        assert r.scenario == dict(base.scenario, planner=r.scenario["planner"])
        assert state.decks == original.decks and state.players == original.players
        assert legal_actions(r, state, state.active) == legal_actions(
            base, original, original.active
        )
    assert base == parent


def test_reject_conflicts_and_incompatible_rules():
    r = flatmates()
    for who in [{}, {"P8": "saver"}, {"P1": "typo"}]:
        with pytest.raises(ValueError):
            assign(r, who)
    with pytest.raises(ValueError):
        assign(table(), SEATS)
    with pytest.raises(ValueError):
        assign(strategies(upgrade(r), {"P1": "passive"}), SEATS)
    with pytest.raises(ValueError):
        strategies(assign(r, SEATS), {"P1": "passive"})


@pytest.mark.parametrize("name", list(read(PRESETS)))
def test_hidden_hands_deck_order_and_unrelated_prices_do_not_change_decisions(name):
    base = flatmates()
    s = setup(base, 15)
    p = s.active
    r = assign(base, {q: name for q in s.order})
    before = deepcopy(s)
    proposals = observe(r, s, p)
    best = plan(r, s, p, legal_actions(r, s, p))
    assert s == before
    a, b = s.order[1:3]
    s.players[a].hand, s.players[b].hand = s.players[b].hand, s.players[a].hand
    for deck in s.decks.values():
        deck.reverse()
    s.memory["purchases"] = {a: {"O04#1": 3}}
    s.memory["responses"] = {b: {p: -3}}
    assert observe(r, s, p) == proposals
    assert plan(r, s, p, legal_actions(r, s, p)) == best


def offer_position():
    r = assign(flatmates(), SEATS)
    s = setup(r, 12)
    for key in ("O04#1", "F44#1"):
        piles = [*s.decks.values(), *(v.hand for v in s.players.values())]
        next(pile for pile in piles if key in pile).remove(key)
    s.players["P1"].hand.append("O04#1")
    s.installed["F44#1"] = ("P2", "R08")
    s.players["P2"].cash = 15
    check(r, s)
    return r, s


def test_same_broker_changes_mind_when_the_target_moves():
    r, s = offer_position()
    c = "O04#1"
    p = "P1"
    q = "P2"
    original = evaluate(r, observe(r, s, p), p, c, 4, q)
    target = score(r, s, q) + r.cards[c].vp
    close = replace(r, config=dict(r.config, victory_target=target))
    dangerous = evaluate(close, observe(close, s, p), p, c, 4, q)
    assert original["delta"] >= original["threshold"]
    assert dangerous["delta"] < dangerous["threshold"]
    assert weights(r, p) == weights(close, p)


def test_seller_learns_only_from_real_responses_and_remembers_cost():
    r, s = offer_position()
    k = "O04#1"
    p, b = "P1", "P2"
    offer = propose(r, s, p, sale(p, b, k, 4)).talk["pending"]
    learn(r, s, "OFFER_CREATED", offer)
    assert "responses" not in s.memory
    view = observe(r, s, p)
    ask = quote(r, view, k, b, 15, 8)
    for _ in range(3):
        learn(r, s, "OFFER_REJECTED", offer)
    assert 0 < quote(r, observe(r, s, p), k, b, 15, 8) < ask
    for _ in range(6):
        learn(r, s, "TRADE_COMMITTED", offer)
    assert quote(r, observe(r, s, p), k, b, 15, 8) > ask
    s.memory["purchases"] = {p: {k: 5}}
    current = observe(r, s, p)
    assert (
        evaluate(r, current, p, k, 3, b)["threshold"]
        > evaluate(r, view, p, k, 3, b)["threshold"]
    )


def test_saver_can_sell_to_fund_rent_and_respects_delayed_scoring():
    r, s = offer_position()
    r = assign(r, dict(P1="saver", P2="broker"))
    s.players["P1"].cash = 0
    v = observe(r, s, "P1")
    only = replace(v, hand=("O04#1",))
    terms, _, _ = search(r, only, 24, [])
    assert terms[0].value == "O04#1"
    s.month = r.config["lease_months"]
    s.seat = len(s.order)
    s.round = r.config["rounds_per_month"]
    assert s.active is None
    assert search(r, replace(observe(r, s, "P1"), hand=only.hand), 24, []) is None


@pytest.mark.parametrize("flag", ["--house", "--v4"])
def test_pinned_strategies_replay_and_cli(flag, tmp_path):
    cli = arguments()
    args = cli.parse_args([flag, "--strategies", *SEATS.values()])
    r = select_rules(cli, args)
    path = tmp_path / "table.jsonl"
    run = simulate(17500, r, ledger=path)
    assert run.inputs["scenario"]["planner"]["profiles"]["P1"]["weights"] == weights(
        r, "P1"
    )
    assert replay(path, r).states[-1].hash() == run.final.hash()
    assert simulate(17500, r).final == run.final
    with pytest.raises(ValueError):
        replay(path, assign(r, dict(SEATS, P1="opportunist")))
    for flag in ("--adaptive", "--table", "--jobs"):
        with pytest.raises(SystemExit):
            select_rules(cli, cli.parse_args([flag, "--strategies", *SEATS.values()]))


def test_diagnostic_silences_furniture_ads_but_keeps_legal_transfers():
    from mental_rental.bargaining import sale_target

    r, s = offer_position()
    limited = assign(r, SEATS, offer_decks=("opportunities",))
    full = observe(r, s, "P1")
    filtered = observe(limited, s, "P1")
    assert sale_target(limited, filtered, "O04#1", "P2")
    k = next(
        key
        for key in full.hand
        if r.cards[key].rooms and sale_target(r, full, key, "P2")
    )
    assert not sale_target(limited, filtered, k, "P2")
    offer = propose(limited, s, "P1", sale("P1", "P2", k, 1))
    assert offer.talk["pending"]["terms"][0]["value"] == k
    with pytest.raises(ValueError):
        assign(r, SEATS, offer_decks=("unknown",))


def test_a_profile_name_has_no_special_case_in_decisions(tmp_path, monkeypatch):
    from mental_rental import profiles
    import json

    presets = read(PRESETS)
    presets["identical"] = presets["broker"]
    path = tmp_path / "example.json"
    path.write_text(json.dumps(presets))
    monkeypatch.setattr(profiles, "PRESETS", path)
    a = simulate(17001, assign(flatmates(), SEATS))
    b = simulate(17001, assign(flatmates(), dict(SEATS, P1="identical")))
    assert a.final.game_id != b.final.game_id
    assert a.final == replace(b.final, game_id=a.final.game_id)
    assert [t["intent"] for t in a.turns] == [t["intent"] for t in b.turns]
