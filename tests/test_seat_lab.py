"""Matched Company research controls must preserve the normal game by default."""

from copy import deepcopy

import pytest

from mental_rental.bedrooms import SEATS, start
from mental_rental.cash_lab import alternative
from mental_rental.company_run import Table, acting, policy_for, replay, simulate
from mental_rental.seat_lab import Trial, clockwise, opening, play, rent_step, terminal


@pytest.mark.parametrize(
    "arm,original", [("standard", "full"), ("no_talks", "noaccess")]
)
@pytest.mark.parametrize("shared", [True, False])
def test_reference_games(arm: str, original: str, shared: bool) -> None:
    row = play(1610008, shared, Trial(arm))
    old = simulate(1610008, shared, original)["result"]
    for key in ("winner", "strikes", "opening"):
        assert row[key] == old[key]
    assert row["month"] == old["months"]
    assert [row[f"vp{i}"] for i in range(1, 5)] == [old[p] for p in SEATS]


@pytest.mark.parametrize(
    "arm,shift",
    [("unknown", 0), ("moves", 0), ("hands", 4), ("standard", 1), ("collection", True)],
)
def test_unsupported(arm: str, shift: int) -> None:
    with pytest.raises(ValueError):
        Trial(arm, shift)


def test_separate_hands_turns_and_final_priority() -> None:
    s = start(77, edition="company")
    assert opening(s, Trial("hands", 1)).hands["P2"] == s.hands["P1"]
    assert opening(s, Trial("moves", 1)).hands["P1"] == s.hands["P2"]
    assert clockwise(-1) == ("P4", "P1", "P2", "P3")
    s.turn = 8
    s.month = 12
    t = Table(policy_for(True, "full", ""), None)
    trial = Trial("moves", 1)
    after, bill = rent_step(s, t, trial)
    assert terminal(s, after, bill, trial)["winner"] == "P1"


def test_shift_odd_dollars_without_changing_collector() -> None:
    s = start(9, edition="company")
    s.turn = 8
    t = Table(policy_for(False, "full", ""), None)
    # Three wallets split the remaining $19.
    s.cash["P3"] = 1
    _, base = rent_step(s, deepcopy(t), Trial())
    _, new = rent_step(s, t, Trial("proposal", 1))
    assert list(base["paid"]) == list(new["paid"]) == list(SEATS)
    assert base["paid"]["P1"] == new["paid"]["P2"] == 7
    assert base["paid"]["P2"] == new["paid"]["P1"] == 6


def test_flip_one_real_last_bill() -> None:
    t = Table(policy_for(True, "full", ""), None)
    s = start(1610008, edition="company")
    while True:
        while s.active:
            s = acting(s, t)
        if s.month == 12:
            break
        s, _ = rent_step(s, t, Trial())
        assert s.status == "running"
    before = deepcopy(s)
    one = Trial("collection", 1)
    first, b = rent_step(s, deepcopy(t), Trial())
    second, c = rent_step(s, t, one)
    assert (first.winner, second.winner) == ("P3", "P4")
    assert before == s
    assert b["bids"] == c["bids"] and b["promises"] == c["promises"]
    assert s.rent == 23 and first.points == second.points
    assert (b["paid"]["P3"], c["paid"]["P3"]) == (1, 8)
    assert terminal(s, first, b, Trial())["winner"] == "P3"
    assert terminal(s, second, c, one)["winner"] == "P4"


@pytest.mark.parametrize(
    "arm,expected",
    [
        ("standard", [8, 0, 0, 0]),
        ("no_insurance", [5, 0, 0, 0]),
        ("no_denial", [8, 5, 5, 5]),
        ("pay_plan", [5, 5, 5, 5]),
    ],
)
def test_previous_gap_and_target_denial(arm: str, expected: list[int]) -> None:
    t = Table(policy_for(True, "full", ""), None)
    t.h.bids_short = {"P4": 4}
    s = start(22, edition="company")
    s.points["P1"] = 16
    s.turn = 8
    _, bill = rent_step(s, t, Trial(arm))
    assert [bill["bids"][p] for p in SEATS] == expected


@pytest.mark.parametrize("arm", ["no_market", "no_deals"])
def test_trade_controls(arm: str) -> None:
    row = play(1610000, True, Trial(arm))
    expected = [14, 17, 16, 15] if arm == "no_market" else [17, 18, 17, 18]
    assert [row[f"vp{i}"] for i in range(1, 5)] == expected


def test_walk_from_sale_and_cover() -> None:
    rows = replay(1610000, False)["rows"]
    alt = alternative(1610000, False, 1, 0, rows[1], rows[0]["state"])
    assert alt.points["P2"] == 17 and alt.points["P1"] == 17
    i = next(i for i, r in enumerate(rows) if r.get("access", {}).get("accepted"))
    cover = rows[i]["access"]
    second = alternative(
        1610000, False, cover["month"], cover["turn"], cover, rows[i - 1]["state"]
    )
    assert second.points["P2"] == 17 and second.points["P1"] == 16
    with pytest.raises(ValueError, match="same decision"):
        alternative(1610000, False, 1, 0, rows[1], rows[1]["state"])
    with pytest.raises(ValueError, match="ordinary outright"):
        alternative(1610000, False, 1, 0, {}, rows[0]["state"])
