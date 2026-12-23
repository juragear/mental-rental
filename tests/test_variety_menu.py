"""Check the live legal menu and staged turns against the 75 printed designs."""

import re
from copy import deepcopy
from dataclasses import replace
from itertools import product
from pathlib import Path

import pytest

from mental_rental.bedroom_cards import FURNITURE, GOALS, get_card
from mental_rental.bedrooms import COMMON, SEATS, Home, moves, stage, start, validate
from mental_rental.model import Data
from mental_rental.variety_cards import card, symbols
from mental_rental.variety_flow import Question
from mental_rental.variety_print import ALTERNATIVES, PRINT

DOCUMENT = Path(__file__).resolve().parents[1] / "card-variety-v1.md"
ROWS = [
    line.strip("|").split("|")
    for line in DOCUMENT.read_text().splitlines()
    if re.match(r"^\|[FO]\d\d#\d+\|", line)
]
ROOMS = dict(zip(COMMON, ("Kitchen", "Lounge", "Bath", "Laundry", "Garage")))
APPLIANCES = {r[0]: r[-1].split() for r in ROWS if len(r) == 6 and "→" not in r[-1]}
POWERS = [r[0] for r in ROWS if r[0] not in APPLIANCES]


def scene(
    room: str, public: list[str], bed: list[str], hand: list[str], company: bool
) -> Home:
    s = Home(
        42,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        edition="variety",
        turn=1,
    )
    if company:
        s.doors[room] = ["P1"]
    for key in public + bed + hand:
        (s.deck if key in FURNITURE else s.reserve).remove(key)
    s.rooms[room] = public
    s.rooms["P2"] = bed
    s.hands["P2"] = hand
    validate(s)
    return s


def draw(s: Home, room: str) -> Data:
    return next(m for m in moves(s) if m["room"] == room and m["kind"] == "Draw")


def test_printed_deck_matches_edition_without_mutating_trade_in():
    assert len(ROWS) == len({r[1] for r in ROWS}) == 75
    assert sorted(r[0] for r in ROWS) == sorted(FURNITURE + GOALS)
    assert (len(APPLIANCES), len(POWERS), len(GOALS)) == (19, 56, 10)
    assert set(PRINT) == set(FURNITURE + GOALS)
    assert ALTERNATIVES == {k: (alt, gate) for k, (alt, _, gate) in APPLIANCES.items()}
    for r in ROWS:
        k, name = r[:2]
        c = card(k)
        assert c.name == name.strip("*")
        assert PRINT[k][1] == r[-1].split(" → ")[-1]
        old = get_card(k, "tradein")
        assert (c.price, c.slots, c.places) == (old.price, old.slots, old.places)
        assert (c.supplies, c.needs) == (old.supplies, old.needs)
        if k in GOALS:
            assert r[2] == c.needs
            continue
        assert r[2] == f"${c.price} / {c.slots}"
        assert r[3] == (" / ".join(ROOMS[t] for t in c.places if t in COMMON) or "—")
        assert r[4] == c.supplies
        if k not in APPLIANCES:
            assert "home" in c.places and c.needs == r[5].split(" → ")[0]
            assert symbols(k, True, True) == (c.supplies,)
        else:
            assert "home" not in c.places and not c.needs
    assert get_card("F02#2", "tradein").name == "Reading lamp"
    assert start(43, edition="variety") == replace(
        start(43, edition="tradein"), edition="variety"
    )
    with pytest.raises(ValueError):
        start(43, capacity=4, edition="variety")


@pytest.mark.parametrize("key", APPLIANCES)
def test_appliance_symbols_in_real_rooms(key):
    alt, _, gate = APPLIANCES[key]
    c = card(key)
    assert alt != c.supplies
    bed = [
        next(k for k in POWERS if card(k).slots == 1 and card(k).needs == symbol)
        for symbol in (c.supplies, alt)
    ]
    for room, company, full in product(c.places, (False, True), (False, True)):
        stock = [key]
        if full:
            filler = next(
                k
                for k in FURNITURE
                if k not in bed
                and room in card(k).places
                and card(k).slots == 3 - c.slots
            )
            stock.append(filler)
        s = scene(room, stock, bed, [], company)
        available = {"alone": not company, "company": company, "full": full}[gate]
        expected = (c.supplies, alt) if available else (c.supplies,)
        assert symbols(key, company, full) == expected
        choices = [v for v in draw(s, room)["visits"] if v["item"] == key]
        assert sorted(v["symbol"] for v in choices) == sorted(expected)
        for v in choices:
            assert card(v["effect"]).needs == v["symbol"]
            assert v["guest"] == ("P1" if company else "")


def finish(s: Home, body: Data) -> tuple[Home, Data]:
    """Answer prompts deterministically, then replay the committed input exactly."""
    original = deepcopy(s)
    for _ in range(12):
        try:
            result = stage(s, body)
        except Question as q:
            assert s == original and q.player in SEATS
            choice = q.options[0] if q.options else str(q.low)
            body["answers"].append([q.player, choice])
            continue
        assert s == original and result == stage(s, deepcopy(body))
        validate(result[0])
        return result
    pytest.fail("Unresolved card choices")


@pytest.mark.parametrize("key", POWERS)
def test_every_printed_power_can_resolve_from_a_legal_visit(key):
    supply = next(
        k
        for k in FURNITURE
        if card(k).supplies == card(key).needs
        and any(t in COMMON for t in card(k).places)
    )
    room = next(t for t in card(supply).places if t in COMMON)
    hand, bed = ([key], []) if key in GOALS else ([], [key])
    s = scene(room, [supply], bed, hand, True)
    old = deepcopy(s)
    m = draw(s, room)
    assert s == old
    [v] = m["visits"]
    assert (v["item"], v["effect"], v["guest"]) == (supply, key, "P1")
    masked = replace(
        s, hands={"P2": hand}, deck=["?"] * len(s.deck), reserve=[], seed=0
    )
    assert moves(masked) == moves(s)
    after, row = finish(s, dict(type="turn", index=m["index"], visit=0, answers=[]))
    assert after.turn == 2 and row["visit"]["effect"] == key
    if key in GOALS:
        assert after.discard[-1] == key and key not in after.hands["P2"]
        solo = replace(s, doors={})
        assert not draw(solo, room)["visits"]
        with pytest.raises(ValueError):
            stage(solo, dict(type="turn", index=m["index"], visit=0))
    else:
        assert after.rooms["P2"] == [key]


def test_new_install_can_complete_a_room_and_unlock_its_secondary_symbol():
    s = scene("R06", ["F24#1"], ["F04#1"], ["F07#1"], False)
    assert not draw(s, "R06")["visits"]
    [m] = [
        m
        for m in moves(s)
        if m["kind"] == "Play"
        and m["room"] == "R06"
        and "install" not in m
        and not m["returns"]
    ]
    assert m["rent"] == 23 and s.rent == 20
    [v] = m["visits"]
    assert (v["item"], v["symbol"], v["effect"]) == ("F24#1", "Fun", "F04#1")
    after, _ = stage(s, dict(type="turn", index=m["index"], visit=0))
    assert after.rent == 23 and after.rooms["R06"] == ["F24#1", "F07#1"]


def test_bedroom_credit_can_fund_a_new_effect_but_not_a_second_effect():
    s = scene("R05", ["F14#1"], ["F03#1"], ["F02#2"], False)
    s.cash["P2"] = 0
    [m] = [m for m in moves(s) if m.get("install") == "P2" and m["room"] == "R05"]
    assert m["cost"] == 0 and m["returns"] == ["F03#1"]
    assert [v["effect"] for v in m["visits"]] == ["F02#2"]
    before = deepcopy(s)
    after, _ = stage(s, dict(type="turn", index=m["index"], visit=0))
    assert after.hands["P2"] == ["F03#1"] and after.cash["P2"] == 2
    assert after.points["P2"] == 1
    for visit in [1, True, [0, 0]]:
        with pytest.raises(ValueError):
            stage(s, dict(type="turn", index=m["index"], visit=visit))
    assert s == before
    full = replace(s, month=4, turn=2, doors={"R05": ["P4", "P1"]})
    validate(full)
    assert not any(m["room"] == "R05" for m in moves(full))


def test_noise_complaint_resolves_after_a_guest_choice_and_cannot_spend_their_cash_twice():
    # The pans supply Fun only with company. Removing them lowers this month's rent.
    s = scene("R05", ["F12#1", "F20#1"], [], ["O36#2"], True)
    s.hands["P1"] = [s.deck.pop()]
    before = deepcopy(s)
    m = draw(s, "R05")
    [v] = m["visits"]
    assert v["symbol"] == "Fun" and s.rent == 23
    body = dict(type="turn", index=m["index"], visit=0)
    with pytest.raises(Question) as err:
        stage(s, body)
    question = err.value
    assert question.player == "P1" and question.hand == s.hands["P1"]
    for invalid in [[["P2", "yes"]], [["P1", "yes"], ["P1", "yes"]], [["P1", "maybe"]]]:
        with pytest.raises(ValueError) as exc:
            stage(s, dict(body, answers=invalid))
        assert not isinstance(exc.value, Question)
    no, _ = stage(s, dict(body, answers=[["P1", "no"]]))
    yes, _ = stage(s, dict(body, answers=[["P1", "yes"]]))
    assert no.rent == 20 and no.discard == ["F12#1", "O36#2"] and no.cash == s.cash
    assert yes.rent == 23 and yes.discard == ["O36#2"]
    assert yes.cash == dict(s.cash, P1=6, P2=10)
    assert yes.points["P2"] == no.points["P2"] == 2
    assert s == before
