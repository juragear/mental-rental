"""Exercise Adaptive 1 through a bedroom installation and a shared-room visit."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bedroom_cards import FURNITURE, GOALS, get_card
from mental_rental.bedrooms import Home, SEATS, moves, stage, start, validate
from mental_rental.model import Data
from mental_rental.variety_flow import Question

BENCH, NEON, MIRROR = "F32#2", "F33#1", "F43#1"
SOURCES = {
    BENCH: ("R06", "F07#1", "Focus"),
    NEON: ("R05", "F18#1", "Coffee"),
    MIRROR: ("R05", "F16#1", "Fresh"),
}


def installation(
    key: str,
    *,
    own: tuple[str, ...] = (),
    guest: tuple[str, ...] = (),
    rival: tuple[str, ...] = (),
    hand: tuple[str, ...] = (),
    company: bool = True,
) -> tuple[Home, Data]:
    room, source, symbol = SOURCES[key]
    s = Home(
        1,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        turn=1,
        edition="adaptive",
    )
    s.rooms[room] = [source]
    s.rooms["P1"], s.rooms["P2"], s.rooms["P4"] = list(guest), list(own), list(rival)
    s.hands["P2"] = [key, *hand]
    if company:
        s.doors[room] = ["P1"]
    for k in (source, *guest, *own, *rival, key, *hand):
        (s.deck if k in FURNITURE else s.reserve).remove(k)
    validate(s)
    original = deepcopy(s)
    [m] = [
        m
        for m in moves(s)
        if m.get("install") == "P2"
        and m["card"] == key
        and m["room"] == room
        and not m["returns"]
    ]
    assert s == original
    i = next(i for i, v in enumerate(m["visits"]) if v["effect"] == key)
    v = m["visits"][i]
    assert (v["item"], v["symbol"], v["guest"]) == (
        source,
        symbol,
        "P1" if company else "",
    )
    return s, dict(type="turn", index=m["index"], visit=i)


def play(s: Home, body: Data, *, cash: int, vp: int, draws: int = 0) -> Home:
    original = deepcopy((s, body))
    after, row = stage(s, body)
    assert (s, body) == original and (after, row) == stage(s, body)
    validate(after)
    visit = row["visit"]
    assert after.rooms["P2"] == [*s.rooms["P2"], visit["effect"]]
    assert (visit["cash"], visit["vp"], visit["draws"]) == (cash, vp, draws)
    assert after.cash == dict(s.cash, P2=s.cash["P2"] - row["cost"] + cash)
    assert after.points == dict(s.points, P2=vp)
    assert after.deck == s.deck[draws:]
    return after


def test_adaptive_preserves_the_deal_and_all_physical_cards() -> None:
    assert start(123, edition="adaptive") == replace(
        start(123, edition="variety"), edition="adaptive"
    )
    for k in FURNITURE + GOALS:
        assert get_card(k, "adaptive") == get_card(k, "variety")
    with pytest.raises(ValueError):
        start(123, capacity=4, edition="adaptive")


def test_workbench_limits_gifts_to_main_supplies_matching_installed_guest_needs() -> (
    None
):
    # The guest needs Focus and Gear. The washstand only supplies Focus as a bonus.
    hand = ("F05#1", "F09#1", "F44#1", "F03#2", "O21#1")
    s, body = installation(BENCH, guest=("F03#1", "F21#1"), hand=hand)
    original = deepcopy(s)
    with pytest.raises(Question) as err:
        stage(s, body)
    q = err.value
    assert q.player == "P2" and q.hand == list(hand)
    assert q.options == ["pass", "F05#1", "F09#1"]
    for gift in q.options[1:]:
        after = play(s, dict(body, answers=[("P2", gift)]), cash=0, vp=2)
        assert after.hands["P1"] == [gift]
        assert after.hands["P2"] == [k for k in hand if k != gift]
    keep = play(s, dict(body, answers=[("P2", "pass")]), cash=3, vp=0)
    assert keep.hands["P2"] == list(hand) and not keep.hands["P1"]
    assert s == original


@pytest.mark.parametrize(
    "answers",
    [
        [("P1", "F05#1")],
        [("P2", "F44#1")],
        [("P2", "O21#1")],
        [("P2", "F02#1")],
        [("P2", "F05#1"), ("P2", "F05#1")],
    ],
)
def test_illegal_gift_rejects_the_entire_turn(answers: list[tuple[str, str]]) -> None:
    s, body = installation(BENCH, guest=("F03#1",), hand=("F05#1", "F44#1", "O21#1"))
    original = deepcopy(s)
    with pytest.raises(ValueError) as err:
        stage(s, dict(body, answers=answers))
    assert not isinstance(err.value, Question)
    assert s == original


@pytest.mark.parametrize(
    "company,guest", [(False, ("F03#1",)), (True, ()), (True, ("F21#1",))]
)
def test_workbench_automatically_takes_cash_without_a_match(
    company: bool, guest: tuple[str, ...]
) -> None:
    s, body = installation(BENCH, company=company, guest=guest, hand=("F05#1",))
    after = play(s, body, cash=3, vp=0)
    assert after.hands["P2"] == ["F05#1"] and not after.hands["P1"]
    with pytest.raises(ValueError):
        stage(s, dict(body, answers=[("P2", "F05#1")]))


@pytest.mark.parametrize(
    "own,guest,rival,vp",
    [
        ((), (), (), 1),
        ((), ("F21#1",), (), 0),
        ((), (), ("F21#1", "F13#1"), 0),
        (("F03#1",), ("F06#1",), ("F21#1",), 1),
        (("F03#1",), (), ("F21#1", "F13#1"), 0),
    ],
)
def test_neon_counts_installed_fun_symbols_in_each_bedroom(
    own: tuple[str, ...], guest: tuple[str, ...], rival: tuple[str, ...], vp: int
) -> None:
    s, body = installation(NEON, own=own, guest=guest, rival=rival, hand=("F31#1",))
    play(s, body, cash=2, vp=vp)


@pytest.mark.parametrize(
    "company,own,guest,vp",
    [
        (False, (), ("F02#1",), 0),
        (True, (), ("F01#1",), 0),
        (True, ("F22#2",), ("F02#1", "F02#2"), 1),
        (True, ("F03#1",), ("F02#1", "F21#1"), 2),
        (True, ("F03#1", "F09#1"), ("F02#1", "F21#1", "F10#1"), 3),
    ],
)
def test_mirror_draws_once_and_scores_distinct_shared_main_symbols(
    company: bool, own: tuple[str, ...], guest: tuple[str, ...], vp: int
) -> None:
    s, body = installation(
        MIRROR, company=company, own=own, guest=guest, rival=("F22#1",)
    )
    after = play(s, body, cash=0, vp=vp, draws=1)
    assert after.hands["P2"] == s.deck[:1] and not after.hands["P1"]
