from dataclasses import replace
import pytest
from mental_rental.model import SCENARIO, load_rules, setup
from mental_rental.commitments import resolve_votes, Choice, decide
from mental_rental.experiments import variant
from mental_rental.household import rent_talk
from mental_rental.simulation import replay, simulate, resume
from mental_rental.audit import rooms, effects, payoff


def rules():
    return variant(
        load_rules(scenario=SCENARIO.with_name("secret.json")), "minimum", "P3"
    )


def test_sealed():
    order = ["P1", "P2", "P3", "P4"]
    spare = dict(zip(order, [1, 1, 0, 0]))
    x = resolve_votes(order, 1, spare, spare, spare, 1)
    assert not x["broken"] and x["charged"]["P2"] == 0
    votes = dict(spare, P1=0)
    x = resolve_votes(order, 1, spare, spare, votes, 1)
    assert x["broken"] == ["P1"] and x["charged"]["P2"] == 1 and not x["avoidable"]
    assert resolve_votes(order, 2, spare, spare, votes, 1)["avoidable"]
    for bad in [
        dict(votes, P3=1),
        dict(votes, P1=-1),
        {},
        dict(votes, P1=2),
        dict(votes, P1=True),
    ]:
        with pytest.raises(ValueError):
            resolve_votes(order, 1, spare, spare, bad, 1)


def test_risk():
    v = Choice(1, 2, 1, False, True, 1)
    assert decide("redundant", v)[0] == 0
    assert decide("redundant", replace(v, gap=2))[0] == 1
    assert decide("risk", v)[0] == 0
    assert decide("risk", replace(v, eviction_risk=True))[0] == 1
    assert decide("keep", v)[0] == 1


def test_binding_trades():
    r = rules()
    s = setup(r, 42)
    s.seat = 4
    s.round = 2
    s.actions = dict.fromkeys(s.order, 0)
    s.players["P1"].cash = 5
    s.players["P2"].cash = 7
    r.scenario["agents"] = {}
    agreement, msg = rent_talk(r, s)
    assert agreement.trades and all(m["kind"] != "reveal" for m in msg)


def test_private_topups(tmp_path):
    r = rules()
    path = tmp_path / "secret.jsonl"
    run = simulate(2, r, ledger=path)
    history = replay(path, r)
    assert history.states[-1] == run.final
    lock = next(
        e
        for e in history.events
        if e["payload"].get("facts", {}).get("kind") == "sealed"
    )
    assert not set(lock["payload"]["facts"]) & {"votes", "charged", "reasons", "broken"}
    reveal = history.events[lock["sequence"]]["payload"]["facts"]
    assert (
        reveal["kind"] == "reveal"
        and reveal["pledges"] == lock["payload"]["facts"]["pledges"]
    )
    assert sum(x["events"] for x in effects(r, run)) == len(payoff(r, run))
    assert len(rooms(r, run)) == 5
    start = next(e["sequence"] for e in history.events if e["type"] == "RENT_SETTLED")
    copy = tmp_path / "resumed.jsonl"
    resume(r, path, history.snapshot(start), copy)
    assert path.read_bytes() == copy.read_bytes()


def test_single_restore():
    r = rules()
    actual = simulate(2, r)
    r.scenario["secret"]["restore"] = dict(player="P3", month=3)
    other = simulate(2, r)
    assert actual.final.winner == "P3" and other.final.winner == "P4"
    assert actual.start.players == other.start.players
    for run in [actual, other]:
        result = next(x for x in run.reveals if x["month"] == 3)
        assert result["pledges"]["P3"] == 1
        assert result["votes"]["P3"] == int(run is other)
