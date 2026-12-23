"""End-to-end examples for both sides of the 56 active Variety cards."""

from copy import deepcopy
from itertools import chain

import pytest

from mental_rental.bedroom_cards import FURNITURE, GOALS
from mental_rental.bedrooms import Home, SEATS, stage, moves, validate
from mental_rental.variety_cards import card
from mental_rental.variety_effects import RECIPES
from mental_rental.variety_events import EVENTS
from mental_rental.variety_flow import Question

P, Q = "P2", "P1"
SOURCES = {
    "Gear": ("R05", "F12#1"),
    "Fun": ("R06", "F27#1"),
    "Fresh": ("R05", "F16#1"),
    "Focus": ("R06", "F07#1"),
    "Coffee": ("R05", "F18#1"),
}


def position(
    key,
    *,
    company=True,
    source=None,
    extra=(),
    bed=(),
    guest=(),
    hand=(),
    theirs=(),
    deck=("F41#1", "F33#1"),
    cash=8,
    wallet=8,
    discard=(),
):
    """One normal draw followed by zero or more available bonus draws."""
    room, item = source or SOURCES[card(key).needs]
    s = Home(1, {p: [] for p in SEATS}, [], GOALS.copy(), turn=1, edition="variety")
    s.rooms[room] = [item, *extra]
    if company:
        s.doors[room] = [Q]
    s.rooms[P].extend(bed)
    s.rooms[Q].extend(guest)
    s.hands[P] = list(hand)
    s.hands[Q] = list(theirs)
    s.cash[P], s.cash[Q] = cash, wallet
    if card(key).slots:
        s.rooms[P].append(key)
    else:
        s.hands[P].append(key)
        s.reserve.remove(key)
    s.deck = ["F49#1", *deck]
    occupied = set(chain(s.deck, discard, *s.hands.values(), *s.rooms.values()))
    s.discard = [k for k in FURNITURE if k not in occupied]
    s.discard.extend(discard)
    for k in discard:
        if k in GOALS:
            s.reserve.remove(k)
    validate(s)
    m = next(m for m in moves(s) if m["room"] == room and m["kind"] == "Draw")
    i = next(
        i for i, v in enumerate(m["visits"]) if v["item"] == item and v["effect"] == key
    )
    return s, dict(type="turn", index=m["index"], visit=i)


def play(key, answers=(), **settings):
    s, body = position(key, **settings)
    initial = deepcopy(s)
    t, row = stage(s, dict(body, answers=list(answers)))
    validate(t)
    assert initial == s and t.turn == s.turn + 1
    v = row["visit"]
    assert v["effect"] == key and v["room"] == row["room"]
    if key in EVENTS:
        assert t.discard[-1] == key and key not in t.hands[P]
    for who, delta in ((P, v), (Q, v.get("partner", {}))):
        assert t.cash[who] - s.cash[who] == delta.get("cash", 0)
        assert t.points[who] - s.points[who] == delta.get("vp", 0)
    check_flows(s, t, v)
    return t, v


def check_flows(before, after, visit):
    """Replay the receipt without consulting any effect or visit rules."""
    s = deepcopy(before)
    s.hands[P].append(s.deck.pop(0))
    piles = dict(s.rooms, **s.hands, discard=s.discard, deck=s.deck)
    for flow in visit["flows"]:
        src, dst, k = flow["src"], flow["dst"], flow["card"]
        if flow["kind"] == "cash":
            assert flow["amount"] > 0 and not k
            if src != "bank":
                s.cash[src] -= flow["amount"]
                assert s.cash[src] >= 0
            if dst != "bank":
                s.cash[dst] += flow["amount"]
        else:
            assert flow["kind"] == "card" and flow["amount"] == 1
            if src == "deck":
                assert s.deck[0] == k
            if src == "discard":
                assert s.discard[-1] == k
            piles[src].remove(k)
            piles[dst].append(k)
    if visit["effect"] in EVENTS:
        s.hands[P].remove(visit["effect"])
        s.discard.append(visit["effect"])
    assert s.cash == after.cash and s.deck == after.deck
    assert s.rooms == after.rooms and s.discard == after.discard
    assert s.hands == after.hands


# Counts are changes to actor VP, guest VP, actor cash, guest cash, and bonus draws.
ROOMS = [
    ("F01#1", [(P, "F41#2")], dict(hand=["F41#2"]), (1, 0, 3, 0, 0)),
    ("F01#1", [], {}, (0, 0, 3, 0, 0)),
    ("F01#2", [], {}, (1, 0, 0, 0, 1)),
    ("F01#2", [], dict(deck=["F33#1"]), (0, 0, 0, 0, 1)),
    ("F02#1", [(P, "F41#1"), (Q, "yes")], {}, (0, 0, 1, -1, 2)),
    ("F02#1", [(P, "F33#1"), (Q, "no")], {}, (0, 0, 0, 0, 2)),
    ("F02#1", [], dict(deck=["F33#1"]), (0, 0, 0, 0, 1)),
    ("F02#2", [], dict(company=False), (1, 0, 2, 0, 0)),
    ("F02#2", [], dict(company=False, source=(P, "F17#1")), (0, 0, 2, 0, 0)),
    ("F02#2", [], {}, (0, 0, 2, 0, 0)),
    ("F03#1", [(Q, "yes")], dict(guest=["F21#1"]), (1, 1, 2, -2, 0)),
    ("F03#1", [(Q, "no")], dict(guest=["F21#1"]), (1, 0, 0, 0, 0)),
    ("F03#1", [], dict(guest=["F21#1"], wallet=1), (1, 0, 0, 0, 0)),
    ("F03#2", [(P, "yes")], {}, (2, 0, -2, 2, 0)),
    ("F03#2", [(P, "no")], {}, (0, 0, 4, 0, 0)),
    ("F04#1", [], dict(bed=["F21#1"]), (1, 0, 3, 0, 0)),
    ("F04#1", [], dict(company=False), (0, 0, 2, 0, 0)),
    ("F04#2", [], dict(guest=["F03#1", "F21#1"]), (1, 0, 0, 0, 2)),
    ("F04#2", [], dict(guest=["F21#1"]), (1, 0, 0, 0, 0)),
    ("F05#1", [(P, "F49#1")], dict(discard=["F45#1"]), (1, 0, 0, 0, 0)),
    ("F05#1", [], dict(discard=["O50#1"]), (1, 0, 0, 0, 0)),
    ("F06#1", [(P, "yes")], {}, (1, 0, -1, 0, 1)),
    ("F06#1", [(P, "no")], {}, (0, 0, 5, 0, 0)),
    (
        "F07#1",
        [(P, "F41#1"), (Q, "F13#1"), (P, "yes")],
        dict(theirs=["F13#1"]),
        (1, 1, 0, 0, 1),
    ),
    (
        "F07#1",
        [(P, "F41#1"), (Q, "F13#1"), (P, "no")],
        dict(theirs=["F13#1"]),
        (0, 0, 0, 0, 1),
    ),
    ("F09#1", [], dict(extra=["F24#1"]), (1, 0, 3, 0, 0)),
    ("F09#1", [], dict(source=("R05", "F14#1"), company=False), (1, 0, 0, 0, 0)),
    ("F10#1", [(P, "yes")], dict(cash=4), (2, 0, -4, 0, 0)),
    ("F10#1", [], dict(cash=3), (0, 0, 4, 0, 0)),
    ("F11#1", [(P, "1")], {}, (1, 0, 1, 2, 0)),
    ("F11#1", [], dict(company=False), (1, 0, 0, 0, 0)),
    ("F11#2", [(Q, "yes")], {}, (1, 1, 3, -1, 0)),
    ("F11#2", [(Q, "no")], {}, (0, 0, 2, 0, 0)),
    ("F13#1", [], dict(source=("R09", "F36#1")), (1, 0, 0, 0, 1)),
    ("F13#1", [], {}, (1, 0, 0, 0, 0)),
    ("F13#2", [], dict(extra=["F12#2", "F18#1"]), (0, 0, 4, 0, 0)),
    (
        "F15#1",
        [(P, "F24#1"), (P, "4"), (Q, "yes")],
        dict(hand=["F24#1"]),
        (1, 0, 6, -2, 0),
    ),
    (
        "F15#1",
        [(P, "F24#1"), (P, "4"), (Q, "no")],
        dict(hand=["F24#1"]),
        (1, 0, 0, 0, 0),
    ),
    ("F17#1", [(Q, "cash")], {}, (1, 0, 0, 4, 0)),
    ("F17#1", [(Q, "point")], {}, (0, 1, 4, 0, 0)),
    ("F17#1", [], dict(company=False), (0, 0, 4, 0, 0)),
    ("F19#1", [(P, "F12#2")], dict(hand=["F12#2"]), (1, 0, 0, 0, 1)),
    ("F19#1", [], dict(hand=["F14#2"], extra=["F12#1"]), (1, 0, 0, 0, 0)),
    ("F21#1", [(P, "F23#1")], dict(hand=["F23#1"]), (1, 0, 2, 0, 0)),
    ("F21#1", [], {}, (0, 0, 2, 0, 0)),
    (
        "F21#2",
        [(P, "F23#1"), (P, "3"), (Q, "yes")],
        dict(hand=["F23#1"]),
        (1, 0, 3, -3, 0),
    ),
    (
        "F21#2",
        [(P, "F23#1"), (P, "3"), (Q, "no")],
        dict(hand=["F23#1"]),
        (0, 0, 3, 0, 0),
    ),
    ("F22#1", [(P, "F49#1"), (Q, "F38#1")], dict(theirs=["F38#1"]), (1, 0, 0, 0, 2)),
    ("F22#1", [(P, "pass"), (Q, "F38#1")], dict(theirs=["F38#1"]), (1, 0, 0, 0, 1)),
    ("F22#2", [], dict(extra=["F07#1"]), (1, 0, 3, 0, 0)),
    ("F22#2", [], dict(company=False), (0, 0, 3, 0, 0)),
    ("F23#1", [], dict(guest=["F21#1", "F23#2"]), (1, 0, 1, 2, 0)),
    ("F23#1", [], dict(company=False), (1, 0, 0, 0, 0)),
    ("F23#2", [(P, "F49#1")], dict(guest=["F32#1"]), (2, 0, 0, 0, 0)),
    ("F23#2", [], dict(guest=["F23#1"]), (0, 0, 4, 0, 0)),
    ("F25#1", [], dict(extra=["F12#1"]), (1, 0, 3, 0, 0)),
    ("F25#1", [], {}, (1, 0, 0, 0, 0)),
    ("F28#1", [(P, "yes"), (Q, "yes")], {}, (2, 2, -1, -1, 0)),
    ("F28#1", [(P, "yes"), (Q, "no")], {}, (1, 0, 0, 0, 0)),
    (
        "F29#1",
        [(P, "F49#1"), (P, "P4"), (P, "6"), ("P4", "yes")],
        dict(company=False),
        (1, 0, 6, 0, 0),
    ),
    ("F29#1", [(P, "pass")], {}, (0, 0, 2, 0, 0)),
    ("F31#1", [(P, "F49#1")], {}, (0, 0, 4, 0, 0)),
    ("F31#1", [(P, "pass")], {}, (0, 0, 3, 0, 0)),
    ("F31#2", [(P, "Fresh")], {}, (1, 0, 2, 0, 1)),
    ("F31#2", [(P, "Focus")], {}, (0, 0, 2, 0, 1)),
    ("F32#1", [(Q, "yes")], {}, (0, 1, 4, -2, 1)),
    ("F32#1", [(Q, "no")], {}, (0, 0, 2, 0, 0)),
    ("F32#2", [(P, "F49#1")], dict(hand=["F14#1"]), (2, 0, 0, 0, 0)),
    ("F32#2", [], {}, (0, 0, 3, 0, 0)),
    ("F33#1", [], dict(deck=[]), (1, 0, 2, 0, 0)),
    ("F33#1", [], dict(deck=[], bed=["F13#1"]), (1, 0, 0, 0, 0)),
    ("F33#2", [(P, "yes")], dict(guest=["F13#1"]), (1, 1, 0, 0, 0)),
    ("F33#2", [], dict(guest=["F41#2"]), (0, 0, 3, 0, 0)),
    ("F34#1", [(P, "F49#1"), (P, "P4")], dict(company=False), (1, 0, 3, 0, 0)),
    ("F34#1", [], {}, (1, 0, 0, 0, 0)),
    ("F34#2", [(P, "F15#1")], dict(hand=["F15#1"]), (1, 0, 2, 0, 0)),
    ("F34#2", [], {}, (0, 0, 4, 0, 0)),
    ("F35#1", [(P, "F33#1")], {}, (1, 0, 0, 0, 2)),
    ("F35#1", [], dict(bed=["F21#1"]), (1, 0, 0, 0, 0)),
    (
        "F38#1",
        [(P, "yes"), (Q, "F19#1"), (Q, "3"), (P, "yes")],
        dict(theirs=["F19#1"]),
        (1, 0, -3, 3, 0),
    ),
    (
        "F38#1",
        [(P, "yes"), (Q, "F19#1"), (Q, "3"), (P, "no")],
        dict(theirs=["F19#1"]),
        (0, 0, 2, 0, 0),
    ),
    ("F41#1", [], dict(deck=[]), (1, 0, 2, 0, 0)),
    ("F41#1", [], dict(deck=[], extra=["F21#1"]), (1, 0, 0, 0, 0)),
    ("F41#2", [], dict(bed=["F09#1", "F23#1"]), (1, 0, 3, 0, 0)),
    ("F41#2", [], dict(bed=["F09#1", "F10#1"]), (0, 0, 3, 0, 0)),
    ("F42#1", [(P, "F11#1")], dict(hand=["F11#1"]), (1, 0, 0, 0, 1)),
    ("F42#1", [], {}, (0, 0, 3, 0, 0)),
    ("F42#2", [(P, "yes")], {}, (0, 0, 1, 0, 1)),
    ("F42#2", [(P, "no")], dict(extra=["F14#1"]), (0, 0, 6, 0, 0)),
    ("F43#1", [], dict(guest=["F02#1"]), (1, 0, 0, 1, 1)),
    ("F43#1", [], {}, (1, 0, 0, 0, 0)),
    (
        "F43#2",
        [(P, "F49#1"), (P, "F11#2")],
        dict(hand=["F11#2", "F21#1"]),
        (1, 0, 0, 0, 1),
    ),
    ("F43#2", [], dict(hand=["F11#2", "F04#1"]), (0, 0, 3, 0, 0)),
    ("F45#1", [], dict(extra=["F14#1"]), (1, 0, 3, 0, 0)),
    ("F45#1", [], dict(extra=["F20#1"]), (1, 0, 0, 0, 0)),
]

EVENT_CASES = [
    ("O04#1", [(P, "0")], {}, (2, 0, 0, 6, 0)),
    ("O04#1", [(P, "3")], {}, (1, 1, 3, 3, 0)),
    ("O04#1", [(P, "6")], {}, (0, 2, 6, 0, 0)),
    ("O07#1", [(Q, "yes")], {}, (1, 1, 2, -2, 2)),
    ("O07#1", [(Q, "no")], {}, (2, 0, 0, 0, 1)),
    ("O08#1", [(P, "F12#1")], {}, (2, 0, 0, 0, 0)),
    ("O08#1", [(P, "pass")], {}, (1, 1, 0, 0, 0)),
    ("O18#1", [(P, "F49#1"), (Q, "F45#1")], dict(theirs=["F45#1"]), (1, 1, 2, 5, 0)),
    ("O18#1", [(P, "pass")], {}, (1, 1, 0, 0, 0)),
    (
        "O18#2",
        [(P, "F49#1"), (Q, "F23#1"), (P, "yes")],
        dict(theirs=["F23#1"]),
        (2, 2, 0, 0, 0),
    ),
    ("O18#2", [(P, "F49#1"), (Q, "pass")], dict(theirs=["F23#1"]), (1, 0, 0, 0, 0)),
    (
        "O21#1",
        [(P, "F11#1"), (Q, "F11#2")],
        dict(hand=["F11#1"], theirs=["F11#2"]),
        (1, 1, 3, 3, 0),
    ),
    (
        "O21#1",
        [(P, "F11#1"), (Q, "pass")],
        dict(hand=["F11#1"], theirs=["F11#2"]),
        (1, 1, 0, 0, 0),
    ),
    ("O36#1", [], dict(extra=["F07#1"]), (2, 2, 0, 0, 0)),
    ("O36#1", [], {}, (1, 1, 0, 0, 0)),
    ("O36#2", [(Q, "yes")], {}, (2, 0, 2, -2, 0)),
    ("O36#2", [(Q, "no")], {}, (2, 0, 0, 0, 0)),
    ("O39#1", [(P, "yes"), (Q, "F27#1")], dict(theirs=["F27#1"]), (2, 2, 0, 0, 0)),
    ("O39#1", [(P, "no")], {}, (1, 1, 3, 3, 0)),
    ("O50#1", [(P, "F49#1")], dict(hand=["F21#1"]), (2, 0, 0, 3, 0)),
    ("O50#1", [], {}, (0, 0, 6, 0, 0)),
]


def test_cases_cover_every_activatable_card():
    assert (
        set(RECIPES) == {k for k in FURNITURE if card(k).needs} == {r[0] for r in ROOMS}
    )
    assert set(EVENTS) == set(GOALS) == {r[0] for r in EVENT_CASES}


@pytest.mark.parametrize("key,answers,settings,want", ROOMS + EVENT_CASES)
def test_rewards(key, answers, settings, want):
    t, v = play(key, answers, **settings)
    assert (
        t.points[P],
        t.points[Q],
        t.cash[P] - settings.get("cash", 8),
        t.cash[Q] - settings.get("wallet", 8),
        v["draws"] + v.get("partner", {}).get("draws", 0),
    ) == want


def test_missing_or_wrong_answer_leaves_state_and_secrets_intact():
    s, body = position("F07#1", theirs=["F11#2"])
    initial = deepcopy(s)
    with pytest.raises(Question) as e:
        stage(s, dict(body, answers=[(P, "F41#1")]))
    q = e.value
    assert q.player == Q and q.hand == ["F11#2"] and q.options == ["pass", "F11#2"]
    assert "F33#1" not in str(q)
    for who, k in [(P, "F11#2"), (Q, "F33#1"), (Q, "F41#1")]:
        with pytest.raises(ValueError):
            stage(s, dict(body, answers=[(P, "F41#1"), (who, k)]))
    assert s == initial


def test_declining_and_accepting_a_trade_are_distinct():
    trade = [(P, "F41#1"), (Q, "F13#1")]
    yes, _ = play("F07#1", trade + [(P, "yes")], theirs=["F13#1"])
    no, _ = play("F07#1", trade + [(P, "no")], theirs=["F13#1"])
    assert yes.hands[P] == ["F49#1", "F13#1"] and yes.hands[Q] == ["F41#1"]
    assert no.hands[P] == ["F49#1", "F41#1"] and no.hands[Q] == ["F13#1"]
    assert no.points == dict.fromkeys(SEATS, 0)


def test_guest_may_save_only_the_actual_fun_source():
    cabinet = ["F13#1"]
    keep, _ = play("O36#2", [(Q, "yes")], source=("R05", "F12#1"), extra=cabinet)
    lose, _ = play("O36#2", [], source=("R05", "F12#1"), extra=cabinet, wallet=1)
    assert keep.rooms["R05"] == ["F12#1", "F13#1"]
    assert lose.rooms["R05"] == ["F13#1"] and lose.discard[-2:] == ["F12#1", "O36#2"]


def test_lost_furnishing_changes_rent_and_cannot_be_recovered_through_event():
    after, _ = play("O08#1", [(P, "F14#2")], extra=["F14#2"])
    assert after.rent == 20 and after.discard[-2:] == ["F14#2", "O08#1"]
    keep, _ = play("O08#1", [(P, "pass")], extra=["F14#2"])
    assert keep.rent == 23


def test_reading_lamp_draws_only_while_stock_lasts():
    sold, _ = play("F02#1", [(P, "F41#1"), (Q, "yes")])
    assert sold.hands[P] == ["F49#1", "F41#1"] and sold.hands[Q] == ["F33#1"]
    refused, _ = play("F02#1", [(P, "F33#1"), (Q, "no")])
    assert refused.discard[-1] == "F41#1"
    empty, _ = play("F02#1", deck=[])
    assert empty.hands[P] == ["F49#1"] and not empty.hands[Q]


def test_abilities_can_use_other_alternatives_but_not_their_own():
    _, v = play("F22#2", company=False, source=(P, "F21#1"))
    assert v["vp"] == 0
    _, v = play("F22#2", company=False, source=(P, "F21#1"), bed=["F02#1"])
    assert v["vp"] == 1
    _, v = play("F09#1", company=False, source=("R05", "F19#1"), extra=["F12#2"])
    assert v["cash"] == 3
    _, v = play("F09#1", source=("R05", "F19#1"), extra=["F12#2"])
    assert v["cash"] == 0


@pytest.mark.parametrize(
    "key,answers,settings,shown",
    [
        ("F01#2", [], {}, ["F41#1"]),
        ("F01#2", [], dict(deck=["F10#1"]), []),
        ("F31#2", [(P, "Fun")], {}, ["F41#1"]),
        ("F19#1", [(P, "F12#1")], dict(hand=["F12#1"]), ["F12#1"]),
        (
            "F43#2",
            [(P, "F49#1"), (P, "F11#2")],
            dict(hand=["F11#2", "F21#1"]),
            ["F49#1", "F11#2", "F21#1"],
        ),
        (
            "O21#1",
            [(P, "F11#1"), (Q, "F11#2")],
            dict(hand=["F11#1"], theirs=["F11#2"]),
            ["F11#1", "F11#2"],
        ),
    ],
)
def test_public_reveals(key, answers, settings, shown):
    _, v = play(key, answers, **settings)
    assert v["reveals"] == shown


@pytest.mark.parametrize(
    "key,answers,settings",
    [
        ("O04#1", [(P, "-1")], {}),
        ("O04#1", [(P, "7")], {}),
        ("F29#1", [(P, "F49#1"), (P, "P3"), (P, "0")], {}),
        ("F29#1", [(P, "F49#1"), (P, "P3"), (P, "9")], {}),
        ("F29#1", [(P, "F49#1"), (P, "P3"), (P, "1"), (Q, "yes")], {}),
        ("F43#2", [(P, "F49#1"), (P, "F10#1")], dict(hand=["F11#2", "F21#1", "F10#1"])),
        ("F28#1", [(P, "yes"), (P, "yes")], {}),
        ("F17#1", [(P, "point")], {}),
        ("O18#1", [(P, "O18#1")], {}),
        ("O50#1", [(P, "F49#1"), (P, "F49#1")], dict(hand=["F01#1", "F01#2"])),
        ("F19#1", [(P, "F27#1")], dict(hand=["F27#1", "F18#1"])),
    ],
)
def test_illegal_choices_are_rejected_before_commit(key, answers, settings):
    s, body = position(key, **settings)
    original = deepcopy(s)
    with pytest.raises(ValueError) as err:
        stage(s, dict(body, answers=answers))
    assert not isinstance(err.value, Question)
    assert s == original
