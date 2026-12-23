"""The largest actual rent payment opens both circuits of the next week."""

from dataclasses import replace

import pytest

from mental_rental.agent_replay import episode
from mental_rental.agent_table import command, fresh, record_line
from mental_rental.bedrooms import Home, stage, start, validate
from mental_rental.score_seat import display
from mental_rental.upkeep import with_tracking


def settle(values, starter="P1", week=2, strikes=0, edition="initiative"):
    s = replace(
        start(29, edition=edition),
        month=week,
        turn=8,
        strikes=strikes,
        starter=starter if edition == "initiative" else "",
    )
    bids = dict(zip(s.seats, values, strict=True))
    new, receipt = stage(
        s, dict(type="rent", promises=dict.fromkeys(s.seats, 5), bids=bids)
    )
    assert s.cash == dict.fromkeys(s.seats, 8) and s.turn == 8
    return new, receipt


@pytest.mark.parametrize(
    "starter,bids,expected",
    [
        ("P1", (6, 7, 6, 8), "P2"),  # last bid of eight only costs one
        ("P1", (7, 4, 4, 5), "P1"),  # outright win can repeat
        ("P2", (6, 6, 2, 6), "P4"),  # P4 reached before P1 and incumbent
        ("P4", (5, 5, 5, 5), "P1"),
        ("P3", (0, 0, 0, 0), "P4"),
        ("P3", (5, 4, 0, 1), "P1"),  # survives a shortfall
    ],
)
def test_initiative(starter, bids, expected):
    s, r = settle(bids, starter)
    assert s.starter == s.active == expected == replace(s, turn=4).active
    assert s.month == 3 and s.strikes == int(sum(bids) < 20)
    assert sum(r["paid"].values()) == min(sum(bids), 20)
    assert r["paid"][expected] == max(r["paid"].values())
    if bids[-1] == 8:
        assert r["paid"]["P4"] == 1


@pytest.mark.parametrize(
    "week,strikes,bid,status",
    [(6, 2, 1, "evicted"), (10, 0, 1, "evicted"), (10, 2, 5, "survived")],
)
def test_no_extra_start_after_terminal_rent(week, strikes, bid, status):
    s, _ = settle([bid] * 4, "P2", week, strikes)
    assert s.status == status and not s.active and s.starter == "P2" and s.month == week


def test_initiative_is_opt_in():
    d = fresh(44, "initiative")
    game = with_tracking(episode(d))
    assert (
        game["edition"] == "initiative-1"
        and game["cards"] == episode(fresh(44, "weeks20"))["cards"]
    )
    assert "First P1" in display(d, "P1", 0)
    assert settle([8, 4, 4, 4], edition="weeks20")[0].active == "P3"
    legacy = fresh(44, "weeks20")
    del legacy["state"]["starter"]
    assert episode(legacy)["edition"] == "weeks20-1"
    with pytest.raises(ValueError):
        validate(replace(start(1, edition="initiative"), starter="P3"))
    with pytest.raises(ValueError):
        validate(replace(start(1, edition="weeks20"), starter="P1"))
    with pytest.raises(ValueError):
        settle([1, 2, 3, 9])


def test_second_bill_uses_the_actual_starter_and_keeps_bids_private():
    d = fresh(88, "initiative")
    for first, amounts in [("P1", [2, 3, 11, 4]), ("P3", [12, 12, 12, 12])]:
        order = Home(**d["state"]).order
        assert order[0] == first
        for p in order * 2:
            before = Home(**d["state"])
            record_line(d, before, command(d, p, ["play", "0"]))
        for p, n in zip(order, amounts, strict=True):
            before = Home(**d["state"])
            line = command(d, p, ["bid", str(n)])
            if line:
                record_line(d, before, line)
            else:
                assert not episode(d)["frames"][-1]["receipt"].get("bids")
    replay = with_tracking(episode(d))
    last = replay["frames"][-1]
    assert last["receipt"]["paid"] == {"P3": 12, "P4": 8, "P1": 0, "P2": 0}
    assert last["state"]["starter"] == "P3"
    assert "P3 · $20" in last["upkeep"]["math"][1]
    assert "Paid 0,0,12,8" in display(d, "P3", 0)
    d["state"]["starter"] = "P2"
    with pytest.raises(ValueError, match="Replay disagrees"):
        episode(d)
