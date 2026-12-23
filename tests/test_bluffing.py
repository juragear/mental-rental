from dataclasses import replace
import pytest

from mental_rental.bluffing import configure, individual, decision, plan_vote
from mental_rental.__main__ import arguments, select_rules
from mental_rental.ledger import replay
from mental_rental.simulation import simulate
from mental_rental.model import setup
from mental_rental.table import flatmates


def base():
    parser = arguments()
    return select_rules(
        parser,
        parser.parse_args(
            [
                "--v4",
                "--strategies",
                "controller",
                "balanced",
                "broker",
                "builder",
                "--seller-mix",
                "PPPP",
            ]
        ),
    )


def test_private_evidence_only_and_explicit_modes():
    s = setup(base(), 1)
    s.memory["credibility"] = {"P1P2": [2, 1]}
    assert decision(s, "P1", "P2", "learn") == (True, 2, 1)
    assert decision(s, "P3", "P2", "learn") == (False, 0, 0)
    assert not decision(s, "P1", "P2", "trust")[0]
    assert decision(s, "P2", "P1", "call")[0]
    assert not decision(s, "P2", "P1", "learn")[0]


def test_unsupported_and_isolated():
    r = base()
    for bad in ("11", "5", "P1"):
        with pytest.raises(ValueError):
            configure(r, bad)
    with pytest.raises(ValueError):
        configure(flatmates())
    v = configure(r, "1234")
    with pytest.raises(ValueError):
        configure(v)
    with pytest.raises(ValueError):
        individual(v, "P1", "cheat")
    assert "bluffing" not in r.scenario
    assert individual(v, "P2", "call").scenario["bluffing"]["overrides"] == {
        "P2": "call"
    }
    assert "overrides" not in v.scenario["bluffing"]


def test_rent_plan_never_overrides_terminal_danger():
    r = configure(base(), "1")
    s = setup(r, 1)
    assert plan_vote(r, s, "P1", 0, 2, False, "old", 2)[0] == 2
    late = replace(s, month=8)
    assert plan_vote(r, late, "P1", 2, 2, False, "old", 2)[0] == 0
    assert plan_vote(r, late, "P1", 2, 2, True, "old", 2) == (2, "old")
    assert plan_vote(r, late, "P2", 2, 2, False, "old", 2) == (2, "old")


@pytest.mark.parametrize("mode", ["trust", "call", "learn"])
def test_prices_signatures_replay_and_memory(mode, tmp_path):
    r = configure(base(), "1234", mode)
    path = tmp_path / "trial.jsonl"
    g = simulate(610000, r, ledger=path)
    assert replay(path, r).states[-1] == g.final
    assert any(e.get("claim") for e in g.negotiations)
    for e in g.negotiations:
        if "challenge" in e:
            assert e["challenge"] == (
                mode == "call" or (mode == "learn" and e["folds"] > e["stands"])
            )
        if "ordinary_ask" in e.get("evaluation", {}):
            assert (
                e["offer"]["terms"][1]["value"] == e["evaluation"]["ordinary_ask"] + 1
            )
    assert all(
        "claim" not in e
        for e in simulate(610000, configure(base(), "1234", speech=False)).negotiations
    )


def test_cli_requires_strategy_model_and_explicit_seats():
    parser = arguments()
    args = [
        "--v4",
        "--strategies",
        "controller",
        "balanced",
        "broker",
        "builder",
        "--seller-mix",
        "PPPP",
    ]
    for options in (
        ["--bluff-seats", "1"],
        args + ["--market-only"],
        args + ["--bluff-seats", "55"],
    ):
        with pytest.raises(SystemExit):
            select_rules(parser, parser.parse_args(options))
    selected = select_rules(
        parser, parser.parse_args(args + ["--bluff-seats", "4", "--market-only"])
    )
    assert selected == configure(base(), "4", rent=False)
