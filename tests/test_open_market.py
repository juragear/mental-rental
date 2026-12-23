"""Verify private appraisals and signed terms in the Open House experiment."""

from dataclasses import asdict, replace

import pytest

from mental_rental.card_trial import card_trial
from mental_rental.finished_rooms import deal, prepare
from mental_rental.open_house import DESIGN, prepare_house
from mental_rental.open_market import Deal, Table, market, settle
from mental_rental.table import flatmates


@pytest.fixture(scope="module")
def rules():
    return prepare_house(card_trial(flatmates(), "open"))


@pytest.mark.parametrize(
    "swap,amount", [("", 4), ("F17#1", 2), ("F17#1", 0), ("F17#1", -3)]
)
def test_signed_terms_are_simultaneous(rules, swap, amount):
    s, _ = deal(rules, 0)
    before = s.hash()
    a = Deal("P1", "P4", "F11#1", amount, swap)
    t = settle(rules, s, DESIGN, a, ("P1", "P4"))
    assert "F11#1" in t.players["P4"].hand and "F11#1" not in t.players["P1"].hand
    if swap:
        assert swap in t.players["P1"].hand and swap not in t.players["P4"].hand
    assert (t.players["P1"].cash, t.players["P4"].cash) == (8 + amount, 8 - amount)
    assert s.hash() == before and t.actions == s.actions
    with pytest.raises(ValueError):
        settle(rules, t, DESIGN, a, ("P1", "P4"))


def test_bad_leg_rolls_back_entire_exchange(rules):
    s, _ = deal(rules, 0)
    before = s.hash()
    a = Deal("P1", "P4", "F11#1", 2, "F17#1")
    for bad in [
        replace(a, swap="O18#1"),
        replace(a, item="O21#1"),
        replace(a, swap="F41#2"),
        replace(a, amount=9),
        replace(a, amount=-9),
        replace(a, amount=True),
        replace(a, amount=0, swap=""),
        replace(a, amount=-1, swap=""),
        replace(a, buyer=a.seller),
        replace(a, item="missing"),
    ]:
        with pytest.raises(ValueError):
            settle(rules, s, DESIGN, bad, (bad.seller, bad.buyer))
    with pytest.raises(ValueError):
        settle(rules, s, DESIGN, a, (a.seller,))
    with pytest.raises(ValueError):
        settle(rules, replace(s, status="survived"), DESIGN, a, (a.seller, a.buyer))
    assert s.hash() == before


@pytest.mark.parametrize(
    "seed,amount,swap",
    [(31, 3, ""), (5, 2, ""), (2, 0, "F34#1"), (9, 4, "F15#1"), (17, -1, "F01#2")],
)
def test_commit_is_exactly_the_last_offer(rules, seed, amount, swap):
    s, _ = deal(rules, seed)
    before = s.hash()
    log = []
    out = market(rules, s, DESIGN, {}, log)
    assert s.hash() == before
    assert log[0]["event"] == "OFFER_CREATED"
    assert (len(log) == 2) == (seed == 31)
    if len(log) == 3:
        assert log[1]["event"] == "COUNTEROFFER_CREATED"
        assert log[1]["actor"] == log[0]["buyer"]
    final = log[-1]
    assert final["event"] == "TRADE_COMMITTED"
    assert (final["amount"], final["swap"]) == (amount, swap)
    assert all(row["reason"] for row in log)
    d = Deal(final["seller"], final["buyer"], final["item"], amount, swap)
    assert final["terms"] == log[-2]["terms"] == [asdict(x) for x in d.terms()]
    assert out.players == settle(rules, s, DESIGN, d, (d.seller, d.buyer)).players
    assert out.memory["open_market"][d.item] == s.month


def test_rejections_are_remembered_and_do_not_move_assets(rules):
    s, _ = deal(rules, 0)
    before = s.hash()
    log = []
    out = market(rules, s, DESIGN, {}, log)
    assert log[-1]["event"] == "OFFER_REJECTED"
    assert out.players == s.players and s.hash() == before and out.memory != s.memory
    second = []
    market(rules, out, DESIGN, {}, second)
    assert not second or second[0] != log[0]
    again = []
    market(rules, s, DESIGN, {}, again)
    assert again == log


def test_pitches_do_not_peek_at_a_buyer_or_an_observer(rules):
    s, _ = deal(rules, 0)
    before = []
    market(rules, s, DESIGN, {}, before)
    assert before[0]["seller"] == "P1" and before[0]["buyer"] == "P4"
    a, b = s.players["P2"].hand, s.players["P3"].hand
    a[:], b[:] = b[:], a[:]
    s.decks["furnishings"].reverse()
    other = []
    market(rules, s, DESIGN, {}, other)
    assert before == other
    c = s.players["P4"].hand
    a[:], c[:] = c[:], a[:]
    changed = []
    market(rules, s, DESIGN, {}, changed)
    assert changed[0] == before[0]
    assert all(
        hand.hand == [] for hand in Table(rules, s, DESIGN).view.players.values()
    )


def test_control_and_reputation_change_appraisal(rules):
    s, _ = deal(rules, 0)
    p, q = "P1", "P4"
    card = "F11#1"
    initial = Table(rules, s, DESIGN)
    for owner, k in [(p, "F12#1"), (q, "F17#1")]:
        s.players[owner].hand.remove(k)
        s.installed[k] = (owner, "R05")
    current = Table(rules, s, DESIGN)
    assert current.fit(q, card).closes and current.fit(q, card).gain == 3
    assert current.fit(q, card).value > initial.fit(q, card).value
    grudge = Table(rules, replace(s, memory={"last_short": {q: True}}), DESIGN)
    hand = s.players[p].hand
    assert grudge.floor(p, q, card, hand, "grudge") > current.floor(
        p, q, card, hand, "grudge"
    )


def test_live_market_restrictions_and_ability_to_trade_at_inspection(rules):
    s, _ = deal(rules, 0)
    for style in ("hold", "combo", "solo"):
        log = []
        assert market(rules, s, DESIGN, dict.fromkeys(s.order, style), log) is s
        assert log == []
    for style in ("hold", "combo"):
        log = []
        market(rules, s, DESIGN, {"P4": style}, log)
        assert log[0]["buyer"] == "P4" and all(not x["swap"] for x in log)
    after = replace(s, actions=dict.fromkeys(s.order, 0), round=2, seat=4)
    log = []
    market(rules, after, DESIGN, {}, log)
    assert log and not after.active and log[-1]["event"] == "TRADE_COMMITTED"
    old = prepare(card_trial(flatmates(), "refit"), DESIGN)
    with pytest.raises(ValueError):
        market(old, s, DESIGN, {}, [])
    with pytest.raises(ValueError):
        market(rules, replace(s, status="evicted"), DESIGN, {}, [])
