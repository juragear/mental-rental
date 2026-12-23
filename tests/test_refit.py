"""Only three live points change in the 65-card revision."""

import pytest

from mental_rental.card_trial import card_trial, omitted, potential
from mental_rental.decor_trial import DECOR, active_decor, decor_text
from mental_rental.engine import check, remove
from mental_rental.finished_rooms import Design, board, deal, prepare
from mental_rental.table import flatmates

D = Design(target=16, private=2, private_step=1, base=20, increase=3)


def rules(variant):
    return prepare(card_trial(flatmates(), variant), D)


def install(s, r, k, p):
    zones = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    next(z for z in zones if k in z).remove(k)
    s.installed[k] = (p, r.cards[k].rooms[0])


def test_deck_stable():
    old, new = rules("luxury"), rules("refit")
    assert new.scenario["card_trial"]["version"] == "furnishings-v2"
    assert old.scenario["card_trial"]["version"] == "furnishings-v1"
    assert omitted(old) == omitted(new) and len(omitted(new)) == 5
    assert deal(old, 610004)[1] == deal(new, 610004)[1]
    assert old.cards == new.cards and old.config == new.config
    updated = decor_text(new)
    assert len(set(updated.values())) == 25 and decor_text(old) == DECOR
    assert {k for k in DECOR if updated[k] != DECOR[k]} == {"F12", "F15", "F24"}


@pytest.mark.parametrize(
    "key,partner,owner,old_point,new_point",
    [
        ("F12#1", "F17#1", "P2", False, True),
        ("F12#2", "F16#1", "P1", True, True),
        ("F12#1", "F11#1", "P1", True, False),
        ("F12#1", "F28#1", "P2", False, False),
        ("F15#1", "F13#1", "P2", False, True),
        ("F15#1", "F21#1", "P2", False, True),
        ("F15#1", "F21#1", "P1", False, False),
        ("F15#1", "F17#1", "P2", False, False),
        ("F15#1", "F31#1", "P2", False, False),
        ("F24#1", "F21#1", "P2", False, True),
        ("F24#2", "F28#1", "P2", True, True),
        ("F24#1", "F21#1", "P1", False, False),
        ("F24#1", "F11#1", "P2", False, False),
    ],
)
def test_effects_and_market(key, partner, owner, old_point, new_point):
    old, new = rules("luxury"), rules("refit")
    s, _ = deal(new, 42)
    install(s, new, partner, owner)
    room = new.cards[key].rooms[0]
    free = new.rooms[room].slots - (
        new.cards[partner].slots if s.installed[partner][1] == room else 0
    )
    before = s.hash()
    assert potential(new, s, "P1", key, room, free) == 1 + 2 * new_point
    assert s.hash() == before
    install(s, new, key, "P1")
    check(new, s)
    before = s.hash()
    assert (key in active_decor(new, s)) == new_point
    assert (key in active_decor(old, s)) == old_point
    assert (
        board(new, s, D).points["P1"] - board(old, s, D).points["P1"]
        == new_point - old_point
    )
    assert s.hash() == before
    remove(s, partner)
    assert key not in active_decor(new, s)


def test_fully_furnished_lounge_does_not_by_itself_score_the_table():
    r = rules("refit")
    s, _ = deal(r, 610004)
    for k in ("F15#1", "F27#1", "F28#1"):
        install(s, r, k, "P1" if k == "F15#1" else "P2")
    check(r, s)
    assert "F15#1" in active_decor(rules("luxury"), s)
    assert "F15#1" not in active_decor(r, s)
