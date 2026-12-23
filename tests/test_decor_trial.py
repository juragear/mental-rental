"""One legal activation and one loss of the bonus for each décor design."""

from dataclasses import replace

import pytest
from mental_rental.decor_trial import DECOR, active_decor
from mental_rental.engine import check, remove
from mental_rental.model import setup
from mental_rental.table import flatmates


# Entries are (furnishing number, owner, room). The final placement turns on the point.
CASES = {
    1: [],
    2: [(7, 1, 1)],
    3: [(11, 1, 5)],
    4: [(6, 4, 4)],
    5: [(16, 1, 5), (32, 1, 9)],
    11: [(17, 1, 5), (12, 2, 5)],
    12: [(16, 1, 5)],
    13: [(21, 3, 6)],
    14: [(17, 2, 5)],
    15: [(27, 3, 6), (22, 2, 6)],
    21: [(22, 2, 6)],
    22: [(7, 3, 3)],
    23: [(6, 1, 1)],
    24: [(28, 2, 6)],
    25: [(31, 1, 9), (11, 3, 5)],
    31: [(36, 2, 9)],
    32: [(27, 1, 6)],
    33: [(28, 2, 6), (47, 1, 8)],
    34: [(13, 1, 5), (21, 1, 6)],
    35: [(50, 2, 7), (47, 1, 8)],
    41: [(1, 1, 1)],
    42: [(47, 1, 8)],
    43: [(49, 3, 7)],
    44: [(7, 1, 1)],
    45: [(14, 2, 5), (31, 3, 9)],
}


def position():
    r = flatmates()
    s = setup(r, 123)
    s.layout = sorted(r.rooms)
    for i in range(1, 5):
        s.players[f"P{i}"].room = f"R0{i}"
    return r, s


def put(s, n, p, t):
    key = f"F{n:02}#1"
    piles = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    next(pile for pile in piles if key in pile).remove(key)
    s.installed[key] = (f"P{p}", f"R0{t}")
    return key


@pytest.mark.parametrize("n", CASES)
def test_live_point(n):
    r, s = position()
    target = put(s, n, 1, (1, 5, 6, 9, 7)[n // 10])
    for placement in CASES[n]:
        last = put(s, *placement)
    check(r, s)
    before = s.hash()
    assert target in active_decor(r, s)
    assert s.hash() == before
    if n == 1:
        s.layout[0], s.layout[1] = s.layout[1], s.layout[0]
    else:
        remove(s, last)
    check(r, s)
    assert target not in active_decor(r, s)


def test_catalogue_and_instances():
    r, s = position()
    assert (
        set(DECOR)
        == {f"F{n:02}" for n in CASES}
        == {c.id for c in r.cards.values() if c.category == "Décor"}
    )
    assert len(set(DECOR.values())) == 25
    put(s, 12, 1, 5)
    piles = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    next(p for p in piles if "F12#2" in p).remove("F12#2")
    s.installed["F12#2"] = ("P1", "R05")
    check(r, s)
    assert active_decor(r, s) == {"F12#1", "F12#2"}
    r.cards["F12#2"] = replace(r.cards["F12#2"], id="unsupported")
    with pytest.raises(ValueError, match="Unknown décor"):
        active_decor(r, s)


def test_diagonals_and_other_owners():
    r, s = position()
    mural = put(s, 13, 1, 5)
    put(s, 2, 1, 1)
    mirror = put(s, 43, 1, 7)
    put(s, 49, 1, 7)
    check(r, s)
    points = active_decor(r, s)
    assert mural not in points and mirror not in points
