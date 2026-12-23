"""Examples for the furnished-room trial. Stable IDs refer to the physical deck."""

from copy import deepcopy

import pytest

from mental_rental.amenity_trial import AMENITIES, Benefit, benefit
from mental_rental.engine import check
from mental_rental.model import setup
from mental_rental.table import flatmates


@pytest.fixture()
def board():
    r = flatmates()
    s = setup(r, 47)
    return r, s


def put(board, code, p="P1", room=None):
    r, s = board
    k = f"{code}#1"
    if room is None:
        room = r.cards[k].rooms[0]
        if r.rooms[room].beds:
            room = s.players[p].room
    zones = [s.decks["furnishings"]] + [pl.hand for pl in s.players.values()]
    next(z for z in zones if k in z).remove(k)
    s.installed[k] = (p, room)
    check(r, s)
    return k


ALONE = {
    "F06": Benefit(cash=4),
    "F07": Benefit(draws=1, refund=1),
    "F09": Benefit(cash=1, draws=1),
    "F10": Benefit(cash=5),
    "F16": Benefit(cash=3),
    "F17": Benefit(cash=3, refund=1),
    "F18": Benefit(draws=1),
    "F19": Benefit(draws=1),
    "F20": Benefit(cash=5),
    "F27": Benefit(draws=1),
    "F28": Benefit(cash=3),
    "F29": Benefit(cash=2),
    "F30": Benefit(cash=2),
    "F36": Benefit(cash=2, draws=1),
    "F38": Benefit(draws=2),
    "F39": Benefit(cash=4),
    "F47": Benefit(cash=2),
    "F48": Benefit(cash=5),
    "F49": Benefit(cash=3),
    "F50": Benefit(cash=4),
}


@pytest.mark.parametrize(("code", "expected"), ALONE.items())
def test_printed_examples(board, code, expected):
    r, s = board
    assert (
        AMENITIES.keys()
        == ALONE.keys()
        == {c.id for c in r.cards.values() if c.category == "Amenity"}
    )
    assert len(set(AMENITIES.values())) == 20
    k = put(board, code)
    before = deepcopy(s)
    assert benefit(r, s, "P1", k) == expected
    assert s == before


@pytest.mark.parametrize(
    ("code", "expected"),
    [
        ("F19", Benefit(draws=1, host_cash=2)),
        ("F27", Benefit(draws=1, host_draws=1)),
        ("F28", Benefit(cash=5)),
        ("F36", Benefit(draws=1)),
        ("F39", Benefit(cash=4, refund=1)),
        ("F50", Benefit(cash=4, host_cash=1)),
    ],
)
def test_guests(board, code, expected):
    r, s = board
    k = put(board, code)
    assert benefit(r, s, "P2", k) == expected


def test_savings_and_emergency(board):
    r, s = board
    safe = put(board, "F10")
    cabinet = put(board, "F49")
    s.players["P1"].cash = 7
    s.strikes = 2
    assert benefit(r, s, "P1", safe) == Benefit(cash=3)
    assert benefit(r, s, "P1", cabinet) == Benefit(cash=5)


def test_kitchen_counts_people_once(board):
    r, s = board
    station = put(board, "F16")
    pantry = put(board, "F18")
    put(board, "F11", "P2")
    assert benefit(r, s, "P1", station) == Benefit(cash=4)
    assert benefit(r, s, "P1", pantry) == Benefit(cash=2, draws=1)


def test_noticeboard_and_storage(board):
    r, s = board
    notice = put(board, "F29")
    rack = put(board, "F38")
    put(board, "F31")
    put(board, "F11", "P2")
    assert benefit(r, s, "P1", notice) == Benefit(cash=3)
    assert benefit(r, s, "P1", rack) == Benefit(draws=1)


def test_speakers_count_edge_neighbours_once(board):
    r, s = board
    sound = put(board, "F30")
    put(board, "F01", "P3")
    put(board, "F02", "P3")
    put(board, "F31")
    assert benefit(r, s, "P1", sound) == Benefit(cash=3)


def test_laundry(board):
    r, s = board
    iron = put(board, "F47")
    rack = put(board, "F48")
    put(board, "F41", "P2", "R08")
    put(board, "F11")
    put(board, "F31")
    assert benefit(r, s, "P1", iron) == Benefit(cash=4)
    assert benefit(r, s, "P1", rack) == Benefit(cash=3)


def test_invalid_requests(board):
    r, s = board
    lamp = put(board, "F02")
    safe = put(board, "F10")
    for p, k in (("P1", lamp), ("P2", safe), ("P1", "F07#1"), ("P9", safe)):
        with pytest.raises(ValueError):
            benefit(r, s, p, k)
