"""Icon 1 scales seats and deals only. The economy stays frozen."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.agent_replay import episode
from mental_rental.agent_table import command, fresh, record_line
from mental_rental.bedrooms import COMMON, SEATS, Home, moves, stage, start, validate
from mental_rental.seat_menu import panel
from mental_rental.variety_seat import rematch, step


@pytest.mark.parametrize("count", [2, 3, 4])
def test_roster_deal_privacy_and_reset(count):
    s = start(57, edition="icon", players=count)
    validate(s)
    assert s.seats == SEATS[:count]
    assert s.rent == 20 and s.capacity == 2
    assert len(s.deck) == 65 - 3 * count
    assert len(s.reserve) == 10 - 2 * count
    assert all(len(v) == 5 for v in s.hands.values())
    assert set(s.rooms) == set(s.seats + COMMON)
    private = replace(s, hands={"P1": s.hands["P1"]}, deck=["?"] * len(s.deck))
    assert moves(private) == moves(s)
    reset, _ = stage(s, dict(type="reset", seed=9))
    assert reset == start(9, edition="icon", players=count)


@pytest.mark.parametrize("count", [0, 1, 5, True, 3.0])
def test_invalid_count(count):
    with pytest.raises(ValueError):
        start(1, edition="icon", players=count)


def test_legacy_count_guard():
    with pytest.raises(ValueError):
        start(1, edition="bonus", players=2)
    assert start(9, edition="icon") == start(9, edition="icon", players=4)


@pytest.mark.parametrize("count", [2, 3, 4])
def test_reveal_rotate_replay(count):
    d = fresh(197, "icon", players=count)
    seats = SEATS[:count]
    for i, p in enumerate(seats * 2):
        s = Home(**d["state"])
        assert s.active == p
        assert len(s.doors) == (i if i < count else 0)
        line = command(d, p, ["play", "1" if i < count else "0"])
        record_line(d, s, line)
    s = Home(**d["state"])
    assert not s.active and not s.doors
    assert command(d, "P1", ["bid", "13"]) == ""
    text = panel(d, "P2")
    assert text == panel({**d, "sealed": {"P1": 0}}, "P2") and "BID" in text
    before = deepcopy(d)
    with pytest.raises(ValueError):
        command(d, "P1", ["bid", "0"])
    assert before == d
    for p in seats[1:]:
        if line := command(d, p, ["bid", "9"]):
            record_line(d, s, line)
    data = episode(d)
    frame = data["frames"][-1]
    assert frame["state"]["active"] == "P2"
    assert list(data["names"]) == list(seats)
    assert list(frame["receipt"]["paid"].values()) == [13, 7] + [0] * (count - 2)


def test_missing_players_cannot_trade_or_view(tmp_path):
    path = tmp_path / "trial.json"
    rematch(path, 1, "icon", players=2)
    with pytest.raises(ValueError):
        step(path, "P3", "show")
    s = start(1, edition="icon", players=2)
    with pytest.raises(ValueError):
        stage(
            s,
            dict(
                type="deal",
                seller="P1",
                buyer="P4",
                item=s.hands["P1"][0],
                swap="",
                amount=1,
            ),
        )


@pytest.mark.parametrize("count", [2, 3])
def test_eliminate_ghosts_on_delivery(count):
    s = start(73, edition="icon", players=count)
    for k, where in [("F34#1", s.rooms["P1"]), ("F50#1", s.rooms["R07"])]:
        for pile in (s.deck, *s.hands.values()):
            if k in pile:
                pile.remove(k)
                break
        where.append(k)
    validate(s)
    m = next(m for m in moves(s) if m["kind"] == "Draw" and m["room"] == "R07")
    k = next(key for key in s.hands["P1"] if key.startswith("F"))
    body = dict(type="turn", index=m["index"], visit=0, answers=[["P1", k]])
    if count == 3:
        invalid = dict(body, answers=body["answers"] + [["P1", "P4"]])
        with pytest.raises(ValueError):
            stage(s, invalid)
        body["answers"].append(["P1", "P3"])
    after, _ = stage(s, body)
    assert k in after.hands[s.seats[-1]]
    assert k in s.hands["P1"]


@pytest.mark.parametrize("count", [2, 3])
def test_no_extra_visitor_and_doors_reset(count):
    s = start(19, edition="icon", players=count)
    for index in range(count):
        menu = moves(s)
        kitchen = [m for m in menu if m["kind"] == "Draw" and m["room"] == "R05"]
        assert bool(kitchen) == (index < 2)
        m = kitchen[0] if kitchen else menu[0]
        s, _ = stage(s, dict(type="turn", index=m["index"], visit=None))
    assert not s.doors and s.active == "P1"


@pytest.mark.parametrize("count", [2, 3])
def test_rent_and_tie_boundary(count):
    s = start(53, edition="icon", players=count)
    s.month = 12
    s.turn = 2 * count
    s.cash = dict.fromkeys(s.seats, 20)
    # Each bid can cover the full rent. The rotating first seat pays first.
    bids = dict.fromkeys(s.seats, 20)
    survived, paid = stage(s, dict(type="rent", promises=bids, bids=bids))
    assert paid["paid"][s.order[0]] == 20 and survived.winner == "P1"
    assert survived.status == "survived" and survived.month == 12
    short = {**dict.fromkeys(s.seats, 0), "P1": 19}
    failed, bill = stage(s, dict(type="rent", promises=bids, bids=short))
    assert bill["short"] == 1 and failed.status == "evicted" and not failed.winner
    assert s.status == "running" and not s.strikes
