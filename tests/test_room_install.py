"""Reciprocity across the starting-player rotation. No seat is reserved."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bedroom_access import History, Profile, best
from mental_rental.bedroom_cards import FURNITURE, GOALS
from mental_rental.bedroom_play import choices
from mental_rental.bedrooms import Home, SEATS, stage, validate
from mental_rental.room_install import propose_install, follow_install


def kitchen():
    s = Home(
        4,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        turn=4,
        edition="communal",
    )
    s.rooms["R05"] = ["F13#2", "F20#1"]
    s.rooms["P2"] = ["F21#1"]
    s.hands["P1"] = ["F12#2", "O36#1", "O07#1"]
    for k in ("F13#2", "F20#1", "F21#1", "F12#2"):
        s.deck.remove(k)
    for k in ("O36#1", "O07#1"):
        s.reserve.remove(k)
    validate(s)
    return s


def take(s, c):
    return stage(s, dict(type="turn", index=c.move["index"], visit=c.visit))


@pytest.mark.parametrize("shared", [True, False])
def test_install_for_access_and_voluntary_yield(shared):
    s = kitchen()
    style = Profile(shared)
    before = deepcopy(s)
    options = choices(s, shared)
    install, pact = propose_install(s, style, History(), options)
    assert s == before
    assert pact["installer"] == "P1" and pact["partner"] == "P2"
    assert "O36" not in str(pact) and "O07" not in str(pact)
    assert best(options).move["kind"] == "Draw" and best(options).score > install.score
    after, row = take(s, install)
    assert row["card"] == pact["item"] == "F12#2"
    assert row["cost"] == 2 and after.rent == 20 and after.points["P1"] == 2
    after, visit = take(after, best(choices(after, shared)))
    assert visit["visit"]["item"] == pact["item"] and after.points["P2"] == 1
    for _ in range(2):
        after, _ = stage(after, dict(type="turn", index=0, visit=None))
    bids = dict.fromkeys(SEATS, 5)
    after, _ = stage(after, dict(type="rent", promises=bids, bids=bids))
    assert after.active == "P2" and after.month == pact["due_month"]
    opts = choices(after, shared)
    assert best(opts).move["room"] == "R05"
    alternative = follow_install(after, style, History(), opts, pact)
    assert alternative and alternative.move["room"] != "R05"
    assert take(after, alternative)[0].doors.get("R05") is None
    assert take(after, best(opts))[0].doors["R05"] == ["P2"]


def test_no_other_private_data_or_draw_order_in_accepted_offer():
    s = kitchen()
    masked = replace(
        s,
        seed=0,
        reserve=[],
        deck=["?"] * len(s.deck),
        hands={p: s.hands[p] for p in ("P1", "P2")},
    )
    assert propose_install(
        masked, Profile(True), History(), choices(masked, True)
    ) == propose_install(s, Profile(True), History(), choices(s, True))


@pytest.mark.parametrize(
    "style",
    [
        Profile(True, access=False),
        Profile(True, solo="P1"),
        Profile(True, skip_access="P2"),
    ],
)
def test_declining_bargains_excludes_either_party(style):
    s = kitchen()
    assert propose_install(s, style, History(), choices(s, True)) is None


def test_no_feasible_future_visit_or_installation():
    s = kitchen()
    for state in (
        replace(s, turn=0),
        replace(s, capacity=1),
        replace(s, month=12),
        replace(s, cash={**s.cash, "P1": 6}),
        replace(s, rooms={**s.rooms, "P2": []}),
    ):
        assert (
            propose_install(state, Profile(True), History(), choices(state, True))
            is None
        )
    h = History(distrust={("P1", "P2"): 1})
    assert propose_install(s, Profile(True), h, choices(s, True)) is None


def test_reneging_and_obsolete_promises():
    s = kitchen()
    style = Profile(True)
    install, pact = propose_install(s, style, History(), choices(s, True))
    t, _ = take(s, install)
    assert follow_install(t, style, History(), choices(t, True), pact) is None
    future = replace(t, month=2, turn=0, doors={})
    opts = choices(future, True)
    assert best(opts).move["room"] == "R05"
    assert follow_install(future, style, History(), opts, pact) is None
    honest = Profile(True, honest="P2")
    assert follow_install(future, honest, History(), opts, pact) is not None
    future.rooms["R05"].remove(pact["item"])
    assert (
        follow_install(future, honest, History(), choices(future, True), pact) is None
    )


def test_no_deal_for_switching_between_equivalent_shared_supplies():
    s = Home(
        4,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        turn=4,
        edition="communal",
    )
    s.rooms["P1"] = ["F07#1"]
    s.rooms["P2"] = ["F34#1"]
    s.hands["P1"] = ["F42#1"]
    for k in ("F07#1", "F34#1", "F42#1"):
        s.deck.remove(k)
    validate(s)
    options = choices(s, True)
    assert best(options).move["room"] == "R07"
    assert any(
        c.move["room"] == "R08" and c.score == best(options).score for c in options
    )
    assert propose_install(s, Profile(True), History(), options) is None
