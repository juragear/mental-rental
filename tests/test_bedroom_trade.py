"""Bedrooms hand-market examples. Only stage() may transfer assets."""

from copy import deepcopy

import pytest

from mental_rental.bedroom_cards import FURNITURE, GOALS
from mental_rental.bedroom_trade import Market, market
from mental_rental.bedrooms import Home, SEATS, stage, start, validate


def coffee():
    hands = {p: [] for p in SEATS}
    hands["P2"].append("F17#1")
    deck = [k for k in FURNITURE if k not in {"F17#1", "F09#1"}]
    s = Home(0, hands, deck, GOALS.copy())
    s.rooms["P1"].append("F09#1")
    validate(s)
    return s


def signed(s, a):
    assert a["accepted"]
    fields = ("seller", "buyer", "item", "amount", "swap")
    out, _ = stage(s, {"type": "deal", **{k: a[k] for k in fields}})
    return out


@pytest.mark.parametrize(
    "seed,amount,swap", [(103, 2, ""), (478, -1, "F21#1"), (535, 0, "F42#1")]
)
def test_cash_and_swaps_stage_exactly_once(seed, amount, swap):
    s = start(seed)
    initial = deepcopy(s)
    a = market(s, "", False, {})
    assert a == market(s, "", False, {}) and s == initial
    assert (a["seller"], a["buyer"]) == ("P2", "P1")
    assert (a["amount"], a["swap"]) == (amount, swap)
    assert a["counter"] == (amount if swap else None)
    assert a["item"].startswith("F") and a["reason"]
    out = signed(s, a)
    assert a["item"] in out.hands["P1"] and a["item"] not in out.hands["P2"]
    if swap:
        assert swap in out.hands["P2"] and swap not in out.hands["P1"]
    assert out.cash["P2"] == 8 + amount and out.cash["P1"] == 8 - amount
    assert s == initial and out.turn == s.turn
    with pytest.raises(ValueError):
        signed(out, a)


def test_seller_quotes_matching_card_and_buyer_counters_to_afford_install():
    s = coffee()
    a = market(s, "", False, {})
    assert (a["ask"], a["counter"], a["amount"]) == (5, 4, 4)
    out = signed(s, a)
    assert out.cash["P1"] == 4
    assert "F17#1" in out.hands["P1"]
    s.cash["P1"] = 6
    assert market(s, "", False, {}) is None
    s.cash["P1"] = 8
    s.strikes = 2
    refusal = market(s, "", False, {})
    assert not refusal["accepted"] and refusal["counter"] == 1
    assert (s.cash["P1"], s.hands["P2"]) == (8, ["F17#1"])


def test_offer_responds_to_lead_broken_promises_and_own_private_goals():
    s = coffee()
    s.cash["P1"] = 11
    first = market(s, "", False, {})
    warning = market(s, "", False, {("P2", "P1"): 2})
    s.points["P1"] = 15
    leading = market(s, "", False, {})
    assert first["ask"] < warning["ask"] < leading["ask"]
    s.points["P1"] = 0
    s.reserve.remove("O04#1")
    s.hands["P2"].append("O04#1")
    validate(s)
    assert market(s, "", False, {}) is None


def test_pitch_ignores_unoffered_hands_and_deck_order():
    s = start(478)
    a = market(s, "", True, {})
    s.hands["P3"], s.hands["P4"] = s.hands["P4"], s.hands["P3"]
    s.deck.reverse()
    s.reserve.reverse()
    assert market(s, "", True, {}) == a
    s.hands["P1"], s.hands["P3"] = s.hands["P3"], s.hands["P1"]
    b = market(s, "", True, {})
    assert all(a[k] == b[k] for k in ("seller", "buyer", "item", "ask"))
    assert a["swap"] != b["swap"]


def test_solo_and_closed_windows_do_not_pitch():
    s = start(103)
    assert market(s, "P3", False, {}) == market(s, "", False, {})
    assert all(market(s, p, False, {}) is None for p in ("P1", "P2"))
    s.turn = 8
    assert market(s, "", False, {}) is None
    s.turn, s.status = 0, "survived"
    assert market(s, "", False, {}) is None


def test_public_supply_and_card_edition_drive_appraisal():
    s = start(0)
    s.deck.remove("F01#1")
    s.rooms["P1"].append("F01#1")
    validate(s)
    base = Market(s, False)
    seat = base.seat(s, "P1", "P2", {})
    s.edition = "communal"
    communal = Market(s, False)
    assert communal.value(seat, "F43#1", []) < base.value(seat, "F43#1", [])
    s.deck.remove("F20#1")
    s.rooms["R05"].append("F20#1")
    validate(s)
    shared = Market(s, True)
    assert shared.value(seat, "F43#1", []) > communal.value(seat, "F43#1", [])
    s.doors["R05"] = ["P3", "P4"]
    occupied = Market(s, True)
    assert occupied.value(seat, "F43#1", []) < shared.value(seat, "F43#1", [])
