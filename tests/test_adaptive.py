"""Adaptive planning can be compared seat by seat without changing the game."""

from copy import deepcopy

import pytest

from mental_rental.__main__ import arguments, select_rules
from mental_rental.engine import legal_actions, ranking
from mental_rental.ledger import RENT, replay
from mental_rental.model import setup
from mental_rental.planner import finish_value, plan, rent_forecast, visible
from mental_rental.simulation import resume, simulate
from mental_rental.social import adaptive, upgrade
from mental_rental.table import flatmates, house


def test_selecting_adaptive_planners_preserves_deal_and_does_not_mutate_base():
    parser = arguments()
    before = flatmates()
    upgraded = select_rules(parser, parser.parse_args(["--v4", "--adaptive"]))
    assert upgraded == upgrade(before)
    assert select_rules(parser, parser.parse_args(["--v4"])) == before
    assert upgrade(before, ["P4", "P1"]) == upgrade(before, ["P1", "P4"])
    mixed = upgrade(before, ["P1"])
    assert adaptive(mixed, "P1") and not adaptive(mixed, "P2")
    assert not adaptive(before, "P1") and before == flatmates()
    a, b = setup(before, 22), setup(upgraded, 22)
    assert a.game_id != b.game_id
    assert (a.players, a.layout, a.decks, a.order) == (
        b.players,
        b.layout,
        b.decks,
        b.order,
    )
    for p in a.order:
        assert legal_actions(upgraded, b, p) == legal_actions(before, a, p)
    for seats in [["P0"], ["P1", "P1"]]:
        with pytest.raises(ValueError):
            upgrade(before, seats)
    with pytest.raises(ValueError):
        upgrade(house())
    for args in [["--adaptive"], ["--adaptive", "--house"]]:
        with pytest.raises(SystemExit):
            select_rules(parser, parser.parse_args(args))


def test_no_hidden_cards_draw_order_or_private_negotiations_in_forecast():
    r = upgrade(flatmates())
    s = setup(r, 101)
    p, q, _, _ = s.order
    s.memory["record"] = {q: [1, 2, 0]}
    s.memory["returns"] = {"R05": [1, q, p, "F12#1", "F11#1"]}
    initial = deepcopy(s)
    choice = plan(r, s, p, legal_actions(r, s, p))
    assert s == initial
    s.players[q].hand.clear()
    s.decks["opportunities"].reverse()
    s.talk["private"] = "ignore"
    s.streams.seed += 1
    assert visible(s, p) == visible(initial, p)
    assert plan(r, s, p, legal_actions(r, s, p)) == choice
    copy = visible(s, p)
    copy.memory["record"][q][0] += 1
    copy.memory["returns"]["R05"].clear()
    assert s.memory == initial.memory


def test_expected_help_changes_the_projected_strike_only_for_new_seats():
    old = flatmates()
    s = setup(old, 4)
    p, q, *_ = s.order
    s.actions = dict.fromkeys(s.order, 0)
    s.players[p].cash = 3
    s.players[q].cash = 14
    s.memory["record"] = {q: [0, 2, 0]}
    for chosen, prior, expected in [
        ([p], [0, 2, 0], 1),
        ([p], [3, 0, 0], 0),
        ([q], [0, 2, 0], 0),
    ]:
        board = deepcopy(s)
        board.memory["record"][q] = prior
        rent_forecast(upgrade(old, chosen), board, p)
        assert board.strikes == expected


def test_finishing_position_uses_real_tiebreaks_and_eviction():
    r = upgrade(flatmates())
    s = setup(r, 42)
    p, q, *_ = s.order
    assert ranking(r, s, p) > ranking(r, s, q)
    assert finish_value(r, s, p) > finish_value(r, s, q)
    s.players[q].cash += 1
    assert finish_value(r, s, p) < finish_value(r, s, q)
    s.strikes = r.config["eviction_strikes"]
    assert finish_value(r, s, q) < -100


def test_rent_history_matches_public_payments_and_resumes_exactly(tmp_path):
    r = upgrade(flatmates())
    src = tmp_path / "adaptive.jsonl"
    run = simulate(12800, r, ledger=src)
    history = replay(src, r)
    assert history.states[-1] == run.final
    assert run.final.memory.get("returns")
    assert run.inputs["scenario"]["planner"]["version"] == "planner-v2"
    for p, player in run.final.players.items():
        payments = [row["paid"] for row in run.settlements if row["player"] == p]
        assert run.final.memory["record"][p] == [
            sum(x > player.rent for x in payments),
            sum(p in v["broken"] for v in run.reveals),
            sum(x < player.rent for x in payments),
        ]
    index = next(
        e["sequence"] for e in history.events if e["type"] == RENT and e["month"] == 5
    )
    resumed = resume(r, src, history.snapshot(index), tmp_path / "continued.jsonl")
    assert resumed.events == history.events
    with pytest.raises(ValueError, match="Manifest"):
        replay(src, flatmates())
