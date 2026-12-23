"""Direct tests for supply-dependent cards, bluffing and independent decisions."""

from copy import deepcopy

import pytest

from mental_rental.bedroom_cards import CARDS, SHARED_POINT, reward
from mental_rental.bedrooms import BedroomTable, start, stage, moves, validate
from mental_rental.bedroom_access import (
    History,
    Profile,
    propose,
    rent,
    value_of_access,
    quote,
    terms,
)
from mental_rental.bedroom_play import choices
from mental_rental.communal_run import profile, replay, simulate, TRIALS, SEATED


def test_edition_reset_is_explicit_and_opening_is_identical():
    table = BedroomTable(1610998, edition="communal")
    base = BedroomTable(1610998)
    assert base.state()["state"] == table.state()["state"]
    assert table.state()["cards_version"] == "bedroom-cards-2"
    after = table.move(dict(type="reset", seed=1, revision=0))
    assert after["cards_version"] == "bedroom-cards-2"
    assert after["state"] == BedroomTable(1, edition="communal").state()["state"]
    with pytest.raises(ValueError):
        start(1, edition="other")
    with pytest.raises(ValueError):
        reward(CARDS["F03"], False, "other")


def test_only_marked_point_changes():
    expected = {
        k for k, c in CARDS.items() if c.vp and (c.draws or c.cash or not c.slots)
    }
    assert expected == SHARED_POINT and len(expected) == 18
    for k, c in CARDS.items():
        original = (c.vp, c.cash, c.draws)
        assert reward(c, True, "communal") == reward(c, False, "base") == original
        assert reward(c, False, "communal") == (
            c.vp - int(k in expected),
            c.cash,
            c.draws,
        )


@pytest.mark.parametrize(
    "edition,at_home,points",
    [("base", True, 2), ("communal", True, 1), ("communal", False, 2)],
)
def test_coffee_first_visit_and_discard(edition, at_home, points):
    s = start(1610998, edition=edition)
    original = deepcopy(s)
    room = "P1" if at_home else "R05"
    action = next(m for m in moves(s) if m["card"] == "F17#1" and m["room"] == room)
    index = next(i for i, x in enumerate(action["visits"]) if x["effect"] == "O04#1")
    t, row = stage(s, dict(type="turn", index=action["index"], visit=index))
    assert row["visit"]["vp"] == t.points["P1"] == points
    assert t.cash["P1"] == 6 and t.discard == ["O04#1"]
    assert s == original


def pending(buyer="P2", seller="P1", price=2):
    return dict(
        buyer=buyer, seller=seller, price=price, turn=0, room="R05", limit=price
    )


def test_pledge_shortage_is_distinct_from_intentional_short_bid():
    s = start(10)
    s.cash["P2"] = 5
    h = History(deals=[pending()])
    first, plan = propose(s, h)
    assert first == plan and h.deals[0]["planned"] == 0
    rent(s, Profile(False), h)
    assert not h.distrust and not h.deals[0]["reneged"]
    s.points["P1"] = 4
    s.cash["P2"] = 7
    meeting = rent(s, Profile(False), h)
    assert meeting["promises"]["P2"] == 7 and meeting["bids"]["P2"] == 5
    assert h.deals[0]["reneged"] == 2 and h.distrust == {("P1", "P2"): 1}
    assert terms(h.deals, "P1") == -2 and terms(h.deals, "P2") == 2


@pytest.mark.parametrize(
    "month,strikes,bluff", [(12, 1, True), (1, 2, True), (2, 1, False)]
)
def test_last_bill_and_critical_or_honest_tables(month, strikes, bluff):
    s = start(0)
    s.month, s.strikes = month, strikes
    s.points["P1"] = 16
    offer = rent(s, Profile(True, bluff=bluff), History())
    assert offer["bids"] == offer["promises"]


def scene():
    s = start(1610998, edition="communal")
    s.hands["P1"].remove("F17#1")
    s.rooms["R05"].append("F17#1")
    s.hands["P3"].remove("F09#1")
    s.rooms["P3"].append("F09#1")
    s.discard.extend(s.hands["P3"])
    s.hands["P3"] = []
    s.turn = 2
    s.doors = {"R05": ["P1"]}
    validate(s)
    return s


def test_consecutive_bargains_cannot_spend_the_same_budget():
    s = scene()
    limit = value_of_access(s, "R05", True, History())
    assert limit >= 1
    h = History(deals=[pending("P3", "P1", limit)])
    assert value_of_access(s, "R05", True, h) == 0
    shifted = deepcopy(s)
    shifted.hands = {"P3": s.hands["P3"]}
    shifted.deck = ["?"] * len(s.deck)
    assert value_of_access(shifted, "R05", True, History()) == limit
    assert quote(s, choices(s, True), "P4", History()) == quote(
        shifted, choices(shifted, True), "P4", History()
    )


@pytest.mark.parametrize("trial", TRIALS)
def test_each_experiment_is_seeded_and_obeys_its_opt_out(trial):
    p = "P3" if trial in SEATED else ""
    a, b = simulate(1610015, "communal", True, trial, p)
    result = replay(1610015, "communal", True, trial, p)
    assert result["result"] == a and result["offers"] == b
    for row in result["rows"]:
        if row.get("event") and trial in ("solo", "bedroom", "skip_market"):
            assert p not in (row["buyer"], row["seller"])
        if trial == "bedroom" and row.get("player") == p:
            assert row["room"] in ("", p)
        if trial == "honest_seat" and "bill" in row:
            assert row["bill"]["bids"][p] >= row["bill"]["promises"][p]
    if trial in ("honest", "silent"):
        assert not a["bluffs"] and not a["underbids"]
    if trial in ("noaccess", "silent"):
        assert not b
    for deal in b:
        if trial in ("solo", "bedroom", "skip_access"):
            assert p not in (deal["buyer"], deal["seller"])
        if trial == "honest_seat" and deal["buyer"] == p:
            assert not deal["bluff"]
        assert deal["price"] <= deal["limit"]
        if deal["bluff"]:
            assert deal["offer"] < deal["limit"]
        if deal["called"]:
            assert deal["bluff"] and deal["counter"] > deal["offer"]


def test_bluffs_can_be_accepted_or_called_and_are_not_guaranteed_rent():
    result = replay(1610015)
    assert any(d["called"] and d["accepted"] for d in result["offers"])
    d = next(d for d in result["offers"] if d["reneged"] > 0)
    assert d["bluff"] and not d["called"] and d["used"] and d["planned"] == 2
    bill = next(
        e["bill"] for e in result["rows"] if e["month"] == d["month"] and "bill" in e
    )
    assert bill["short"] == 2 and bill["promises"]["P1"] - bill["bids"]["P1"] == 2


@pytest.mark.parametrize(
    "trial,seat", [("solo", ""), ("solo", "P5"), ("fake", ""), ("full", "P2")]
)
def test_bad_profiles(trial, seat):
    with pytest.raises(ValueError):
        profile(True, trial, seat)
