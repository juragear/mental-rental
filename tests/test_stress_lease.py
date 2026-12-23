"""Hostile and endgame cases for four-seat tabletop rent settlement."""

from dataclasses import replace
from itertools import permutations, product

import pytest

from mental_rental.commitments import resolve_votes
from mental_rental.engine import check, score, settle_month
from mental_rental.household import Exchange, consent, default_rent, propose_rent
from mental_rental.household import public_plan, rent_talk
from mental_rental.model import Rules, State, setup
from mental_rental.table import table


@pytest.fixture
def r() -> Rules:
    return table(haggle=True)


def due(r: Rules, wallets=(8, 8, 8, 8), month=1, strikes=0) -> State:
    s = setup(r, 42)
    s.seat, s.round, s.month, s.strikes = 4, 2, month, strikes
    s.actions = dict.fromkeys(s.order, 0)
    for p, cash in zip(sorted(s.order), wallets, strict=True):
        s.players[p].cash = cash
    return s


def place(s, k, owner, room=""):
    zones = [*s.decks.values(), *(x.hand for x in s.players.values())]
    next(zone for zone in zones if k in zone).remove(k)
    if room:
        s.installed[k] = (owner, room)
    else:
        s.players[owner].hand.append(k)


def sign(r, s, proposer, shares, trades=()):
    deal = propose_rent(r, s, proposer, shares, trades)
    for p in s.order:
        if p != proposer:
            deal = consent(s, deal, p)
    return deal


def test_overpayment_rejected_before_any_signature(r):
    s = due(r)
    before = s.hash()
    with pytest.raises(ValueError):
        propose_rent(r, s, "P1", dict.fromkeys(s.order, 8))
    assert s.hash() == before


@pytest.mark.parametrize("replacement", [True, 1.0])
def test_forged_boolean_or_float_cannot_pass_as_one(r, replacement):
    s = due(r, (1, 7, 7, 7))
    payment = default_rent(r, s)
    changed = tuple((p, replacement if n == 1 else n) for p, n in payment.shares)
    before = s.hash()
    with pytest.raises(ValueError):
        settle_month(r, s, {}, replace(payment, shares=changed))
    assert s.hash() == before


def test_secret_cap_applies_only_to_default_topups(r):
    s = due(r, (5, 9, 7, 7))
    before = s.hash()
    with pytest.raises(ValueError):
        default_rent(r, s, {"P2": 2})
    capped = default_rent(r, s, {"P2": 1})
    short, rows = settle_month(r, s, {}, capped)
    assert short.strikes == 1 and rows["P2"]["household_short"] == 1
    signed = sign(r, s, "P2", dict(P1=5, P2=9, P3=7, P4=7))
    paid, rows = settle_month(r, s, {}, signed)
    assert not paid.strikes and rows["P2"]["paid"] == 9
    assert s.hash() == before


def test_automatic_ballot_never_discards_a_signed_public_split(r):
    s = due(r, (5, 9, 7, 7))
    hand = s.players["P1"].hand
    for k in hand.copy():
        hand.remove(k)
        s.decks[r.cards[k].deck].append(k)
    before = s.hash()
    public, discussion = public_plan(r, s)
    payment, messages = rent_talk(r, s)
    assert public.proposer == "landlord" or payment == public
    assert not any(line["kind"] == "accept" for line in discussion)
    assert any(line["kind"] == "default" for line in messages)
    assert [m["kind"] for m in messages[-2:]] == ["sealed", "reveal"]
    assert not {"votes", "broken", "charged", "reasons"}.intersection(messages[-2])
    assert messages[-1]["charged"]["P2"] == 1
    assert messages[-1]["short"] == 1 and s.hash() == before


def test_deliberate_trade_free_override_survives_ballot_stage(r, monkeypatch):
    s = due(r, (5, 9, 7, 7))
    deal = sign(r, s, "P1", dict(P1=5, P2=9, P3=7, P4=7))
    monkeypatch.setattr("mental_rental.household.public_plan", lambda r, s: (deal, []))
    assert rent_talk(r, s) == (deal, [])


@pytest.mark.parametrize("proposer", ["P1", "P2", "P3", "P4"])
def test_zero_rent_for_a_card_cash_and_post_payment_goal(r, proposer):
    s = due(r, (1, 20, 7, 7))
    place(s, "O50#1", "P1")
    place(s, "F16#1", "P2", "R05")
    place(s, "F17#1", "P2", "R05")
    before = s.hash()
    shares = dict(P1=0, P2=14, P3=7, P4=7)
    exchange = Exchange("P1", "P2", "O50#1")
    trades = exchange, Exchange("P1", "P3", "cash")
    deal = sign(r, s, proposer, shares, trades)
    result, rows = settle_month(r, s, {"P2": "O50#1"}, deal)
    assert [rows[p]["cash"] for p in sorted(s.order)] == [0, 6, 1, 0]
    assert rows["P2"]["goal"] == "O50#1" and score(r, result, "P2") == 7
    assert result.players["P2"].banked == ["O50#1"]
    assert "O50#1" not in result.players["P1"].hand
    poorer = sign(r, s, proposer, shares, (exchange, Exchange("P2", "P3", "cash")))
    with pytest.raises(ValueError):
        settle_month(r, s, {"P2": "O50#1"}, poorer)
    assert s.hash() == before


def test_side_trade_rejects_duplication_or_funding_an_outlay_twice(r):
    s = due(r, (7, 8, 7, 7))
    place(s, "O18#1", "P1")
    shares = dict.fromkeys(s.order, 7)
    before = s.hash()
    card = Exchange("P1", "P2", "O18#1")
    cash = Exchange("P2", "P1", "cash")
    for bad in [
        (card, replace(card, target="P3")),
        (replace(card, source="P3"),),
        (replace(card, amount=2),),
        (cash, cash),
        (replace(cash, amount=True),),
        (replace(cash, source="P4"),),
    ]:
        with pytest.raises(ValueError):
            propose_rent(r, s, "P3", shares, bad)
    offer = sign(r, s, "P3", shares, (card, cash))
    for bad_offer in [
        replace(offer, trades=(card,)),
        replace(offer, signed=("P1",) * 4),
        replace(offer, signed=offer.signed[:-1]),
    ]:
        with pytest.raises(ValueError):
            settle_month(r, s, {}, bad_offer)
    assert s.hash() == before


def test_all_binary_promises_and_votes_charge_the_first_volunteers(r):
    for order in permutations(r.scenario["seats"]):
        spare = dict.fromkeys(order, 1)
        spare[order[-1]] = 0
        for bits in product((0, 1), repeat=6):
            pledged = dict(zip(order, (*bits[:3], 0), strict=True))
            voted = dict(zip(order, (*bits[3:], 0), strict=True))
            for gap in (1, 2, 3, 4):
                result = resolve_votes(list(order), gap, spare, pledged, voted, 1)
                for name, choices in (("charged", voted), ("honest", pledged)):
                    first = [p for p in order if choices[p]][:gap]
                    assert result[name] == {p: int(p in first) for p in order}
                assert result["broken"] == [p for p in order if pledged[p] > voted[p]]
                assert result["short"] == max(0, gap - sum(voted.values()))
                assert result["avoidable"] == (
                    sum(voted.values()) < gap <= sum(pledged.values())
                )


def setup_leader(r, month, strikes, paid):
    s = due(r, (7, 7, 7, 7 if paid else 6), month, strikes)
    for k, room in [
        ("F05#1", s.players["P1"].room),
        ("F15#1", "R05"),
        ("F25#1", "R06"),
        ("F35#1", "R09"),
        ("F45#1", "R07"),
    ]:
        place(s, k, "P1", room)
    place(s, "O36#1", "P1")
    check(r, s)
    assert score(r, s, "P1") == 20
    return s


@pytest.mark.parametrize(
    "month,strikes,paid,status,winner",
    [
        (11, 2, True, "survived", "P1"),
        (11, 1, False, "running", None),
        (11, 2, False, "evicted", None),
        (12, 1, False, "survived", "P1"),
        (12, 2, False, "evicted", None),
    ],
)
def test_shared_eviction_precedes_victory_and_missed_rent_blocks_claims(
    r, month, strikes, paid, status, winner
):
    s = setup_leader(r, month, strikes, paid)
    before = s.hash()
    if not paid:
        with pytest.raises(ValueError):
            settle_month(r, s, {"P1": "O36#1"})
    after, rows = settle_month(r, s, {"P1": "O36#1"} if paid else {})
    assert (after.status, after.winner) == (status, winner)
    assert rows["P1"]["points"] == 20 + 3 * paid
    assert after.strikes == strikes + int(not paid)
    assert s.hash() == before


def test_last_month_tie_order_cash_then_slots_then_original_first_player(r):
    s = due(r, month=12)
    p, q = s.order[:2]
    place(s, "F03#1", p, s.players[p].room)
    place(s, "F04#1", q, s.players[q].room)
    assert score(r, s, p) == score(r, s, q) == 3
    assert settle_month(r, s, {})[0].winner == q
    s.players[p].cash += 1
    assert settle_month(r, s, {})[0].winner == p
    tied = due(r, month=12)
    assert settle_month(r, tied, {})[0].winner == p
