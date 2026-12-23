from collections import Counter
from copy import deepcopy

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.balance import balanced, tune
from mental_rental.bargaining import demand, observe, sale
from mental_rental.combos import combos
from mental_rental.engine import Action, legal_actions, resolve, score
from mental_rental.model import setup
from mental_rental.negotiation import propose, respond, commit
from mental_rental.planner import plan, visible
from mental_rental.simulation import replay, simulate


def give(s, k, p, room=""):
    for pile in [*s.decks.values(), *(x.hand for x in s.players.values())]:
        if k not in pile:
            continue
        pile.remove(k)
        if room:
            s.installed[k] = p, room
        else:
            s.players[p].hand.append(k)
        return
    raise AssertionError(k)


def test_separate_manifest_same_components():
    old = combos()
    r = balanced()
    assert old == combos() and r.cards.keys() == old.cards.keys()
    assert Counter(c.category for c in r.cards.values()) == {
        "Décor": 50,
        "Amenity": 20,
        "": 10,
    }
    cfg = r.scenario["household"]
    assert Counter(cfg["event_tokens"][c.id] for c in r.cards.values() if c.goal) == {
        0: 4,
        1: 4,
        2: 2,
    }
    assert r.config["victory_target"] == 20 and not r.scenario["combo"]["reserve"]
    assert setup(r, 100).game_id != setup(old, 100).game_id
    assert any(
        "O36#2" in v.hand for seed in range(8) for v in setup(r, seed).players.values()
    )
    for k, c in r.cards.items():
        assert c.deck == old.cards[k].deck and c.rooms == old.cards[k].rooms
        if c.goal:
            assert c.vp == r.scenario["balance"]["goals"][c.id]
        if c.effect["op"] == "contract":
            assert c.effect["amount"] == r.scenario["jobs"]["contracts"][c.id]["pay"]


@pytest.mark.parametrize(
    "field,value",
    [("shift", 1), ("rent", 27), ("goals", {}), ("utility", 0), ("wage", False)],
)
def test_bad_tuning_fails(field, value):
    cfg = balanced().scenario["balance"]
    with pytest.raises(ValueError):
        tune({**cfg, field: value})


def test_sellers_avoid_handing_over_victory_but_trade_stays_legal():
    r = balanced()
    s = setup(r, 7)
    p, q = s.order[:2]
    give(s, "F21#1", q, "R06")
    k = "O07#1"
    give(s, k, p)
    s.players[q].cash = 15
    s.players[p].cash = 0
    assert (q, k) in demand(r, s, p)
    r.config["victory_target"] = score(r, s, q) + r.cards[k].vp
    assert (q, k) not in demand(r, s, p)
    o = propose(r, s, p, sale(p, q, k, 2))
    sig = o.talk["pending"]["digest"]
    result = commit(r, respond(o, q, sig, "accept"), sig)
    assert k in result.players[q].hand and k in s.players[p].hand


def test_no_peeking_for_price_or_choice():
    r = balanced()
    s = setup(r, 71)
    p, a, b, _ = s.order
    t = deepcopy(s)
    t.players[a].hand, t.players[b].hand = t.players[b].hand, t.players[a].hand
    for deck in t.decks.values():
        deck.reverse()
    assert visible(s, p) == visible(t, p)
    assert observe(r, s, p) == observe(r, t, p)
    assert plan(r, s, p, legal_actions(r, s, p)) == plan(
        r, t, p, legal_actions(r, t, p)
    )


def test_work_bonus_and_tuned_wage():
    r = balanced()
    s = setup(r, 6)
    p = s.active
    k = "O04#1"
    give(s, k, p)
    t = resolve(r, s, p, Action("Event", k))
    assert s.actions == t.actions
    u = resolve(r, t, p, Action("Work"))
    assert (
        u.players[p].cash - s.players[p].cash
        == r.config["work_wage"] + r.cards[k].effect["amount"]
    )


def test_replay_and_cli(tmp_path):
    parser = arguments()
    args = parser.parse_args(["--balanced", "--seed", "123"])
    r = select_rules(parser, args)
    assert r == balanced()
    f = tmp_path / "turns.jsonl"
    g = simulate(args.seed, r, ledger=f)
    assert replay(f, r).states[-1] == g.final
    assert simulate(args.seed, r).final == g.final
    assert g.final.winner or g.final.status == "evicted"
    with pytest.raises(SystemExit):
        select_rules(parser, parser.parse_args(["--balanced", "--combos"]))


@pytest.mark.parametrize(
    "field,value",
    [
        ("contracts", {}),
        ("job_loss", -1),
        ("hand", [2, 3]),
        ("hand", [2]),
        ("focus", "true"),
    ],
)
def test_unsupported_experiment_data(field, value):
    with pytest.raises(ValueError):
        tune({**balanced().scenario["balance"], field: value})


def test_fundraiser_experiment_is_opt_in():
    original = balanced()
    variant = tune(dict(original.scenario["balance"], fund={"O18": 4, "O36": 6}))
    s = setup(variant, 59)
    p, q = s.order[:2]
    k = "O36#1"
    give(s, k, p)
    a = Action("Event", k, targets=(p, q), approvals=(q,))
    assert a in legal_actions(variant, s, p) and a not in legal_actions(original, s, p)
    with pytest.raises(ValueError):
        resolve(variant, s, p, a)
    u = resolve(variant, s, p, a, (q,))
    for x in s.order:
        assert u.players[x].cash == s.players[x].cash + (6 if x in (p, q) else 0)
        assert u.actions[x] == s.actions[x] - int(x in (p, q))


def test_deficit_is_not_bartered_for_a_certain_strike():
    from mental_rental.household import public_plan

    r = balanced()
    s = setup(r, 10)
    s.seat = len(s.order)
    p, q, a, b = s.order
    for x, cash in zip((p, q, a, b), (0, 8, 5, 5)):
        s.players[x].cash = cash
    offer, lines = public_plan(r, s)
    assert sum(dict(offer.shares).values()) < r.scenario["household"]["rent"]
    assert not offer.trades and all(not line["trades"] for line in lines)
