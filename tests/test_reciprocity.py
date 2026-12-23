"""Receipt of an opening furniture proposal is the only reciprocity signal."""

from dataclasses import replace

import pytest

from mental_rental.bargaining import observe
from mental_rental.ledger import replay
from mental_rental.model import setup
from mental_rental.profiles import assign
from mental_rental.reciprocity import enable_reciprocity, record, willing
from mental_rental.simulation import simulate
from mental_rental.table import flatmates, house


SEATS = dict(P1="balanced", P2="builder", P3="broker", P4="controller")


def pitch(r, s, seller, buyer, furniture=True, event="OFFER_CREATED"):
    key = next(k for k, c in r.cards.items() if bool(c.rooms) == furniture)
    item = dict(kind="hand", source=seller, target=buyer, value=key)
    record(r, s, event, dict(initiator=seller, terms=[item]))


def test_open_once_then_require_direct_offer_from_this_partner():
    base = assign(flatmates(), SEATS)
    r = enable_reciprocity(base, ["P1"])
    s = setup(r, 32000)
    original = observe(r, s, "P1").strategy
    assert willing(r, original, "P2")
    pitch(r, s, "P1", "P2")
    pitch(r, s, "P1", "P2")
    pitch(r, s, "P2", "P3")
    pitch(r, s, "P2", "P1", False)
    pitch(r, s, "P2", "P1", event="COUNTEROFFER_CREATED")
    current = observe(r, s, "P1").strategy
    assert current.furniture_offers == (("P1", "P2"),)
    assert original.furniture_offers == ()
    assert observe(r, s, "P4").strategy.furniture_offers == ()
    assert not willing(r, current, "P2")
    assert willing(r, current, "P3")
    assert willing(r, observe(r, s, "P2").strategy, "P3")
    assert willing(base, current, "P2")
    pitch(r, s, "P2", "P1")
    assert willing(r, observe(r, s, "P1").strategy, "P2")


def test_no_baseline_memory_and_learner_can_observe_without_blocking():
    r = assign(flatmates(), SEATS)
    s = setup(r, 32000)
    before = s.hash()
    pitch(r, s, "P3", "P2")
    assert s.hash() == before
    planner = dict(r.scenario["planner"], seller_adaptation={})
    learner = replace(r, scenario=dict(r.scenario, planner=planner))
    pitch(learner, s, "P3", "P2")
    v = observe(learner, s, "P3").strategy
    assert v.furniture_offers == (("P3", "P2"),)
    assert willing(learner, v, "P2")


def test_seat_validation():
    for seats in ([], ["P1", "P1"], ["P5"]):
        with pytest.raises(ValueError):
            enable_reciprocity(assign(flatmates(), SEATS), seats)
    with pytest.raises(ValueError):
        enable_reciprocity(flatmates(), ["P1"])


@pytest.mark.parametrize("edition", [flatmates, house])
def test_play_only_repeats_a_pitch_after_both_have_offered(tmp_path, edition):
    r = enable_reciprocity(assign(edition(), SEATS), list(SEATS))
    ledger = tmp_path / "reciprocal.jsonl"
    run = simulate(32000, r, ledger=ledger)
    seen = set()
    for event in run.negotiations:
        item = event["offer"]["terms"][0]
        if event["type"] != "OFFER_CREATED" or not r.cards[item["value"]].rooms:
            continue
        a, b = item["source"], item["target"]
        assert (a, b) not in seen or (b, a) in seen
        seen.add((a, b))
    assert seen
    assert run.final == replay(ledger, r).states[-1]
