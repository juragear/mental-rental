"""The default share binds. Housemates can offer any spare cash toward the gap."""

from itertools import product

import pytest

from mental_rental.commitments import ballot, fair_pledges, intentions, resolve_votes
from mental_rental.engine import settle_month
from mental_rental.household import consent, default_rent, propose_rent, rent_talk
from mental_rental.model import Rules, State, setup
from mental_rental.social import favour
from mental_rental.table import flatmates, house


@pytest.fixture
def rules() -> Rules:
    return flatmates()


def meeting(r: Rules, amounts: tuple[int, ...]) -> State:
    s = setup(r, 42)
    s.seat, s.round = 4, 2
    s.actions = dict.fromkeys(s.order, 0)
    for p, cash in zip(sorted(s.order), amounts, strict=True):
        player = s.players[p]
        player.cash = cash
        for k in player.hand:
            s.decks[r.cards[k].deck].append(k)
        player.hand.clear()
    return s


def test_single_helper_can_save_the_lease(rules):
    wallets = (3, 13, 8, 8)
    s = meeting(rules, wallets)
    before = s.hash()
    split, lines = rent_talk(rules, s)
    lock, reveal = lines[-2:]
    assert lock["kind"] == "sealed" and lock["pledges"]["P2"] == 5
    assert not {"broken", "charged", "reasons", "votes"}.intersection(lock)
    assert reveal["charged"]["P2"] == 5 and reveal["short"] == 0
    after, _ = settle_month(rules, s, {}, split)
    assert not after.strikes and all(v.cash == 0 for v in after.players.values())
    assert s.hash() == before
    old = house()
    legacy, _ = rent_talk(old, meeting(old, wallets))
    assert dict(legacy.shares)["P2"] == 9


def test_public_split_remains_binding_and_one_payment_only(rules):
    s = meeting(rules, (3, 17, 8, 8))
    split = propose_rent(rules, s, "P2", dict(P1=0, P2=16, P3=8, P4=8))
    for p in ("P1", "P3", "P4"):
        split = consent(s, split, p)
    after, _ = settle_month(rules, s, {}, split)
    assert after.players["P2"].cash == 1 and after.players["P1"].cash == 3
    assert not after.strikes and after.month == 2
    with pytest.raises(ValueError):
        default_rent(rules, s, {"P2": 6})


def test_clockwise_change_rotates_and_does_not_count_as_betrayal(rules):
    s = meeting(rules, (3, 11, 11, 8))
    for month, first in ((1, "P2"), (2, "P3")):
        s.month = month
        split, lines = rent_talk(rules, s)
        reveal = lines[-1]
        assert reveal["pledges"] == reveal["votes"] == dict(P1=0, P2=3, P3=3, P4=0)
        assert reveal["charged"][first] == 3 and sum(reveal["charged"].values()) == 5
        assert reveal["broken"] == [] and sum(dict(split.shares).values()) == 32


def test_exhaust_small_budgets_cover_exactly_if_possible():
    order = ["P1", "P2", "P3", "P4"]
    for amounts in product(range(5), repeat=4):
        budgets = dict(zip(order, amounts, strict=True))
        for gap in range(1, 9):
            offers = fair_pledges(order, gap, budgets)
            assert all(0 <= offers[p] <= min(gap, budgets[p]) for p in order)
            if sum(amounts) < gap:
                assert not any(offers.values())
                continue
            bound = max(offers.values())
            assert sum(min(x, bound - 1) for x in amounts) < gap <= sum(offers.values())
            assert all(offers[p] == min(bound, budgets[p]) for p in order)
            result = resolve_votes(order, gap, budgets, offers, offers, gap)
            assert not result["short"] and sum(result["charged"].values()) == gap


def test_refusal_trust_and_betrayal_survive_budgeting(rules):
    s = meeting(rules, (3, 11, 11, 12))
    spare = dict(P1=0, P2=3, P3=3, P4=4)
    rules.scenario["agents"] = {"P2": "leech", "P4": "freeloader"}
    vote = ballot(rules, s, spare, 5, ("P1",))
    assert vote["pledges"] == dict(P1=0, P2=3, P3=3, P4=0)
    assert vote["broken"] == ["P2"] and vote["short"] == 2 and vote["avoidable"]
    s.strikes = 2
    assert not ballot(rules, s, spare, 5, ("P1",))["short"]
    s.strikes = 0
    rules.scenario["agents"] = {}
    favour(s, "P2", "P1", -2)
    assert ballot(rules, s, spare, 1, ("P1",))["broken"] == ["P2"]


def test_unsalvageable_bill_does_not_consume_voluntary_cash(rules):
    s = meeting(rules, (3, 11, 8, 8))
    payment, lines = rent_talk(rules, s)
    assert not any(lines[-1]["votes"].values())
    after, _ = settle_month(rules, s, {}, payment)
    assert after.strikes == 1 and after.players["P2"].cash == 3


def test_ballot_independent_of_pledge_and_limited_by_gap(rules):
    spare = dict(P1=0, P2=9, P3=1, P4=0)
    order = list(spare)
    cap, _, offers = intentions(rules, order, spare, 5)
    assert offers == dict(P1=0, P2=4, P3=1, P4=0)
    actual = dict(offers, P2=5, P3=0)
    result = resolve_votes(order, 5, spare, offers, actual, cap)
    assert not result["short"] and result["broken"] == ["P3"]
    for bad in [dict(actual, P2=n) for n in (-1, True, 1.0, 6)] + [dict(actual, P3=2)]:
        with pytest.raises(ValueError):
            resolve_votes(order, 5, spare, offers, bad, cap)
    with pytest.raises(ValueError):
        fair_pledges(order, 5, dict(spare, P1=-1))
    with pytest.raises(ValueError):
        fair_pledges(order[1:], 5, spare)
