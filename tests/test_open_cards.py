"""Open House v3. Legal examples for every local condition and activation."""

from dataclasses import replace

import pytest

from mental_rental.amenity_trial import AMENITIES, Benefit, amenity_text, benefit
from mental_rental.card_trial import card_trial, omitted, potential, reward, utility
from mental_rental.decor_trial import active_decor, decor_text
from mental_rental.engine import check, remove
from mental_rental.finished_rooms import Design, board, deal, prepare
from mental_rental.table import flatmates


D = Design(target=16, private=2, private_step=1, base=20, increase=3)


def rules(variant):
    return prepare(card_trial(flatmates(), variant), D)


@pytest.fixture()
def position():
    r = rules("open")
    s, _ = deal(r, 610000)
    s.layout = sorted(r.rooms)
    for p in range(1, 5):
        s.players[f"P{p}"].room = f"R0{p}"
    check(r, s)
    return r, s


def place(position, number, owner=1, room=None):
    r, s = position
    key = f"F{number:02}#1"
    location = f"R0{room}" if room else r.cards[key].rooms[0]
    zones = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    next(z for z in zones if key in z).remove(key)
    s.installed[key] = (f"P{owner}", location)
    check(r, s)
    return key


# The final piece in each list switches the live bonus on.
DECOR_EXAMPLES = {
    1: [],
    2: [(7, 1, 1)],
    3: [(2, 1, 1)],
    4: [(6, 4, 4)],
    5: [(6, 1, 1)],
    11: [(17, 1, 5), (12, 2, 5)],
    12: [(17, 2, 5)],
    13: [(21, 2, 6)],
    14: [(16, 2, 5)],
    15: [(21, 2, 6)],
    21: [(24, 2, 6)],
    22: [(17, 2, 5)],
    23: [(27, 2, 6)],
    24: [(21, 2, 6)],
    25: [(11, 2, 5), (31, 3, 9)],
    31: [(39, 2, 9)],
    32: [(36, 2, 9)],
    33: [(21, 2, 6), (47, 2, 8)],
    34: [(21, 2, 6)],
    35: [(27, 1, 6)],
    41: [(43, 1, 7)],
    42: [(49, 2, 7)],
    43: [(49, 2, 7)],
    44: [(47, 1, 8)],
    45: [(49, 2, 7)],
}


@pytest.mark.parametrize("number", DECOR_EXAMPLES)
def test_individual_live_bonus(position, number):
    r, s = position
    k = place(position, number)
    for partner in DECOR_EXAMPLES[number]:
        last = place(position, *partner)
    before = s.hash()
    assert k in active_decor(r, s)
    assert s.hash() == before
    if number == 1:
        s.layout[0], s.layout[1] = s.layout[1], s.layout[0]
    else:
        remove(s, last)
    check(r, s)
    assert k not in active_decor(r, s)


AMENITY_EXAMPLES = {
    6: Benefit(cash=4),
    7: Benefit(draws=1),
    9: Benefit(cash=1, draws=1),
    10: Benefit(cash=3),
    16: Benefit(cash=3),
    17: Benefit(cash=3),
    18: Benefit(draws=1),
    19: Benefit(draws=1),
    20: Benefit(cash=5),
    27: Benefit(draws=1),
    28: Benefit(cash=3),
    29: Benefit(cash=3),
    30: Benefit(cash=2),
    36: Benefit(draws=1),
    38: Benefit(draws=2),
    39: Benefit(cash=4),
    47: Benefit(cash=3),
    48: Benefit(cash=5),
    49: Benefit(cash=4),
    50: Benefit(cash=4),
}


@pytest.mark.parametrize(("number", "own"), AMENITY_EXAMPLES.items())
def test_amenities_have_no_refund(position, number, own):
    r, s = position
    k = place(position, number)
    before = s.hash()
    assert benefit(r, s, "P1", k) == own
    if number < 11:
        with pytest.raises(ValueError, match="private"):
            benefit(r, s, "P2", k)
    else:
        guest = {
            17: Benefit(cash=3, host_cash=2),
            19: Benefit(draws=1, host_cash=2),
            27: Benefit(draws=1, host_draws=1),
            28: Benefit(cash=5),
            50: Benefit(cash=4, host_cash=1),
        }.get(number, own)
        assert benefit(r, s, "P2", k) == guest
    assert s.hash() == before


@pytest.mark.parametrize(
    ("number", "extras", "expected"),
    [
        (7, [(5, 1, 1), (10, 1, 1)], Benefit(draws=2)),
        (10, [(3, 1, 1)], Benefit(cash=5)),
        (16, [(11, 2, 5), (12, 3, 5)], Benefit(cash=5)),
        (18, [(12, 2, 5)], Benefit(cash=2, draws=1)),
        (29, [(24, 2, 6)], Benefit(cash=4)),
        (30, [(17, 2, 5), (21, 2, 6), (31, 2, 9)], Benefit(cash=4)),
        (36, [(31, 2, 9)], Benefit(cash=2, draws=1)),
        (36, [(31, 1, 9)], Benefit(draws=1)),
        (38, [(39, 1, 9)], Benefit(draws=1)),
        (47, [(41, 2, 8), (43, 3, 8)], Benefit(cash=5)),
        (48, [(45, 1, 8)], Benefit(cash=3)),
    ],
)
def test_local_combos(position, number, extras, expected):
    r, s = position
    k = place(position, number)
    for placement in extras:
        place(position, *placement)
    assert benefit(r, s, "P1", k) == expected


def test_geometry_and_offsite_exclusions(position):
    r, s = position
    bike = place(position, 39)
    cabinet = place(position, 49)
    mural = place(position, 13)
    place(position, 1)
    assert mural not in active_decor(r, s)
    # Move the master bedroom between the garage and bathroom.
    s.layout[0], s.layout[7] = s.layout[7], s.layout[0]
    assert mural in active_decor(r, s)
    assert benefit(r, s, "P1", bike) == Benefit(cash=5)
    assert benefit(r, s, "P1", cabinet) == Benefit(cash=5)


def test_guest_and_both_owners_gain(position):
    r, s = position
    poster = place(position, 21)
    assert potential(r, s, "P2", "F24#1", "R06", 2) == 3
    sofa = place(position, 24, 2)
    assert active_decor(r, s) == {poster, sofa}
    assert board(r, s, D).points == {"P1": 3, "P2": 4, "P3": 0, "P4": 0}
    s.installed[sofa] = ("P1", "R06")
    assert not active_decor(r, s)
    station = place(position, 16, 4)
    place(position, 11, 2)
    place(position, 12, 1)
    assert reward(r, s, "P3", station, 1) == Benefit(cash=6)
    assert utility(r, s, "P3", station, 1) == 6


def test_reject_unknown_and_unavailable(position):
    r, s = position
    key = place(position, 12)
    with pytest.raises(ValueError):
        benefit(r, s, "P1", key)
    r.cards[key] = replace(r.cards[key], id="UNKNOWN")
    with pytest.raises(ValueError, match="Unknown"):
        active_decor(r, s)
    coffee = place(position, 17)
    r.cards[coffee] = replace(r.cards[coffee], id="UNKNOWN")
    with pytest.raises(ValueError, match="Unsupported"):
        benefit(r, s, "P1", coffee)


def test_open_deck_and_legacy_isolation():
    old, new = rules("refit"), rules("open")
    assert old.scenario["card_trial"]["version"] == "furnishings-v2"
    assert new.scenario["card_trial"]["version"] == "furnishings-v3"
    assert new.cards == old.cards
    assert omitted(old) == omitted(new)
    assert deal(old, 1610006)[1] == deal(new, 1610006)[1]
    assert len({k for k, c in new.cards.items() if c.rooms} - omitted(new)) == 65
    assert set(decor_text(new)) == {f"F{n:02}" for n in DECOR_EXAMPLES}
    assert set(amenity_text(new)) == {f"F{n:02}" for n in AMENITY_EXAMPLES}
    assert len(set(decor_text(new).values())) == 25
    assert len(set(amenity_text(new).values())) == 20
    assert amenity_text(old) == AMENITIES
    assert not any("token" in text for text in amenity_text(new).values())
