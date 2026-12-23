"""Company changes printed effects, preserving deck IDs, openings and solo furniture."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bedroom_cards import COMPANY, FURNITURE, GOALS, get_card, reward
from mental_rental.bedrooms import SEATS, Home, moves, stage, start, validate
from mental_rental.model import Data


SOURCES = {
    "Coffee": "F17#1",
    "Fun": "F13#1",
    "Fresh": "F16#1",
    "Gear": "F12#1",
    "Focus": "F19#1",
}
SOCIAL = [k for k in FURNITURE + GOALS if k[:3] in COMPANY]


def scene(effect: str, *, with_partner: bool = True) -> Home:
    s = Home(
        1,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        turn=7,
        edition="company",
    )
    k = SOURCES[get_card(effect).needs]
    s.deck.remove(k)
    s.rooms["R05"].append(k)
    if effect in GOALS:
        s.reserve.remove(effect)
        s.hands["P4"].append(effect)
    else:
        s.deck.remove(effect)
        s.rooms["P4"].append(effect)
    if with_partner:
        s.doors["R05"] = ["P2"]
    validate(s)
    return s


def kitchen(s: Home) -> Data:
    return next(m for m in moves(s) if m["room"] == "R05" and not m["card"])


def test_exact_inventory_unchanged_opening_and_exclusive_edition():
    assert len(FURNITURE + GOALS) == 75 and len(SOCIAL) == 25
    assert set(GOALS) <= set(SOCIAL)
    assert len(COMPANY) == 18
    base = start(1610078, edition="communal")
    company = start(1610078, edition="company")
    assert replace(base, edition="company") == company
    assert get_card("O04#1", "company").name == "Coffee break"
    assert get_card("O04#1", "communal").name == "All-nighter"
    for k in FURNITURE:
        for public in (False, True):
            c = get_card(k)
            assert reward(c, public, "company") == reward(c, public, "communal")
    for n in (1, 4):
        with pytest.raises(ValueError, match="two shared seats"):
            start(4, n, edition="company")


@pytest.mark.parametrize("key", SOCIAL)
def test_both_paid_once_before_the_last_meeple_leaves(key: str):
    s = scene(key)
    old = deepcopy(s)
    chosen = kitchen(s)
    assert len(chosen["visits"]) == 1
    a, row = stage(s, dict(type="turn", index=chosen["index"], visit=0))
    assert a.turn == 8 and not a.doors
    assert s == old
    x = get_card(key, "company")
    card = COMPANY[key[:3]]
    vp, cash, draws = card.bonus
    qvp, qcash, qdraw = card.partner
    assert a.points == dict(P1=0, P2=qvp, P3=0, P4=x.vp + vp)
    assert a.cash == dict(P1=8, P2=8 + qcash, P3=8, P4=8 + x.cash + cash)
    first = 1 + x.draws + draws
    assert a.hands["P4"] == s.deck[:first]
    assert a.hands["P2"] == s.deck[first : first + qdraw]
    assert a.deck == s.deck[first + qdraw :]
    assert row["visit"]["partner"] == dict(player="P2", vp=qvp, cash=qcash, draws=qdraw)
    assert a.discard == ([key] if key in GOALS else [])
    assert a.rooms == s.rooms


@pytest.mark.parametrize("key", SOCIAL)
def test_no_company_without_a_present_roommate(key: str):
    s = scene(key, with_partner=False)
    s.doors["R06"] = ["P2"]
    action = kitchen(s)
    previous = kitchen(replace(s, edition="communal"))
    if key in GOALS:
        assert previous["visits"] and not action["visits"]
        with pytest.raises(ValueError):
            stage(s, dict(type="turn", index=action["index"], visit=0))
    else:
        assert action["visits"] == previous["visits"]
        assert "partner" not in action["visits"][0]


@pytest.mark.parametrize(
    "effect,actor,other",
    [
        ("O04#1", (0, 4, 0), (0, 4, 0)),
        ("O07#1", (2, 0, 0), (0, 0, 1)),
        ("O08#1", (2, 0, 0), (1, 0, 0)),
        ("O18#1", (2, 0, 0), (0, 2, 0)),
        ("O21#1", (2, 0, 0), (0, 2, 0)),
        ("O36#1", (2, 0, 0), (2, 0, 0)),
        ("O39#1", (2, 0, 0), (0, 3, 0)),
        ("O50#1", (2, 0, 0), (0, 3, 0)),
        ("F28#1", (2, 0, 0), (1, 0, 0)),
        ("F11#1", (0, 5, 0), (0, 2, 0)),
        ("F15#1", (1, 1, 1), (0, 1, 0)),
    ],
)
def test_printed_examples(effect, actor, other):
    v = kitchen(scene(effect))["visits"][0]
    keys = ("vp", "cash", "draws")
    assert tuple(v[k] for k in keys) == actor
    assert tuple(v["partner"][k] for k in keys) == other


@pytest.mark.parametrize("left", [0, 1, 2, 3])
def test_normal_draw_then_activator_then_partner(left: int):
    s = scene("F02#1")
    s.discard.extend(s.deck[left:])
    del s.deck[left:]
    action = kitchen(s)
    t, _ = stage(s, dict(type="turn", index=action["index"], visit=0))
    assert t.hands["P4"] == s.deck[:2]
    assert t.hands["P2"] == s.deck[2:]
    assert not t.deck


def test_no_event_in_bedroom_or_with_wrong_symbol():
    s = scene("O04#1")
    s.rooms["P4"] = s.rooms["R05"]
    s.deck.remove("F12#1")
    s.rooms["R05"] = ["F12#1"]
    validate(s)
    assert not any(m["visits"] for m in moves(s))
    assert reward(get_card("O04#1", "company"), False, "company") == (0, 0, 0)


def test_install_and_party_or_skip_and_keep_the_event():
    s = scene("O36#2")
    s.hands["P4"].append(s.rooms["R05"].pop())
    play = next(m for m in moves(s) if m["room"] == "R05" and m["card"])
    step = dict(type="turn", index=play["index"], visit=0)
    old = deepcopy(s)
    with pytest.raises(ValueError):
        stage(s, dict(step, partner="P1"))
    assert s == old
    t, _ = stage(s, step)
    assert t.points == dict(P1=0, P2=2, P3=0, P4=2)
    skipped, _ = stage(s, dict(step, visit=None))
    assert skipped.hands["P4"] == ["O36#2"]
    assert not sum(skipped.points.values())


def test_ordinary_card_remains_personal_and_other_hands_are_hidden():
    s = scene("F06#1")
    assert "partner" not in kitchen(s)["visits"][0]
    s = scene("O04#1")
    masked = replace(s, hands={"P4": s.hands["P4"]}, deck=["?"] * len(s.deck))
    assert moves(masked) == moves(s)


def test_two_events_share_a_symbol_but_only_the_chosen_one_resolves():
    # The acting player promised House party but can legally play Movie marathon.
    s = scene("O36#1")
    s.reserve.remove("O07#1")
    s.hands["P4"].append("O07#1")
    action = kitchen(s)
    assert [v["effect"] for v in action["visits"]] == ["O36#1", "O07#1"]
    t, _ = stage(s, dict(type="turn", index=action["index"], visit=1))
    assert t.discard == ["O07#1"] and "O36#1" in t.hands["P4"]
    assert t.points["P4"] == 2 and t.points["P2"] == 0
    assert t.hands["P2"] == [s.deck[1]]
