"""Hostile and cooperative exchanges in the four-seat tabletop edition."""

from copy import deepcopy
from itertools import permutations, product

import pytest

from mental_rental.engine import (
    Action,
    check,
    legal_actions,
    resolve,
    score,
    settle_month,
)
from mental_rental.household import default_rent
from mental_rental.model import setup
from mental_rental.negotiation import Term, commit, next_party, propose, respond
from mental_rental.table import table
from mental_rental.territory import keys


@pytest.fixture(scope="module")
def rules():
    return table(haggle=True)


def signature(s):
    return s.talk["pending"]["digest"]


def unanimous(rules, s):
    token = signature(s)
    while q := next_party(s):
        s = respond(s, q, token, "accept")
    return commit(rules, s, token)


def free_sale(rules):
    s = setup(rules, 2)
    return resolve(rules, s, "P1", Action("Event", "O50#1"))


def work(rules, s):
    return resolve(rules, s, s.active, Action("Work"))


def windows(rules):
    start = setup(rules, 2)
    free = free_sale(rules)
    paid = work(rules, free)
    rent = paid
    while rent.active:
        if not rent.used:
            rent = work(rules, rent)
        rent = resolve(rules, rent, rent.active, Action("End"))
    return start, free, paid, rent


def test_a_trade_response_belongs_to_one_game(rules):
    cash = (Term("cash", "P2", "P3", 3),)
    a, b = [propose(rules, setup(rules, seed), "P2", cash) for seed in (0, 1)]
    assert a.game_id != b.game_id and a.active == b.active
    with pytest.raises(ValueError):
        respond(b, "P3", signature(a), "accept")


def test_stale_response_across_two_branches_of_same_free_play(rules):
    free = free_sale(rules)
    asks = []
    for n in (1, 3):
        paid = unanimous(
            rules, propose(rules, free, "P2", (Term("cash", "P2", "P3", n),))
        )
        asks.append(propose(rules, paid, "P4", (Term("cash", "P2", "P4", 4),)))
    a, b = asks
    assert a.game_id == b.game_id and a.sequence == b.sequence
    assert (a.players["P2"].cash, b.players["P2"].cash) == (7, 5)
    with pytest.raises(ValueError):
        respond(b, "P2", signature(a), "accept")
    assert work(rules, unanimous(rules, b)).players["P2"].cash == 1


def test_counter_requires_the_original_initiator(rules):
    s = setup(rules, 0)
    a, b, c, _ = s.order
    first = propose(rules, s, a, (Term("cash", a, b, 1),))
    try:
        second = propose(rules, first, b, (Term("cash", b, c, 1),), signature(first))
    except ValueError:
        # Rejecting the replacement and requiring a new deal is also safe.
        assert first.talk["signed"] == [a]
    else:
        assert a in second.talk["pending"]["participants"]
        assert second.talk["signed"] == [b]


def test_duplicate_legs_cannot_expose_a_private_card(rules):
    s = setup(rules, 0)
    a, b, c, _ = s.order
    errors = []
    for k in (s.players[a].hand[0], s.players[c].hand[0]):
        terms = (Term("hand", a, b, k), Term("hand", b, a, k))
        with pytest.raises(ValueError) as failure:
            propose(rules, s, b, terms)
        errors.append(str(failure.value))
    assert errors[0] == errors[1]


def test_cash_cannot_be_spent_twice_or_borrowed_mid_swap(rules):
    s = setup(rules, 12)
    a, b, c, _ = s.order
    original = deepcopy(s)
    legal = 0
    for x, y in product(range(11), repeat=2):
        terms = (Term("cash", a, b, x), Term("cash", b, a, y))
        if not (1 <= x <= 8 and 1 <= y <= 8 and x != y):
            with pytest.raises(ValueError):
                propose(rules, s, a, terms)
            continue
        result = unanimous(rules, propose(rules, s, a, terms))
        assert (result.players[a].cash, result.players[b].cash) == (
            8 - x + y,
            8 + x - y,
        )
        legal += 1
    assert legal == 56 and s == original
    for amount in (-1, True, 0, 4):
        with pytest.raises(ValueError):
            propose(rules, s, a, (Term("cash", a, b, 5), Term("cash", a, c, amount)))
    assert s == original


def test_room_assignments_require_beds_and_existing_residents(rules):
    s = setup(rules, 12)
    old = tuple(s.players[p].room for p in s.order)
    choices = ("R01", "R02", "R03", "R04")
    accepted = 0
    for rooms in product(choices, repeat=4):
        terms = tuple(
            Term("room", p, p, new)
            for p, new in zip(s.order, rooms)
            if s.players[p].room != new
        )
        initiator = terms[0].source if terms else s.active
        fits = all(rooms.count(k) <= (2 if k == "R01" else 1) for k in choices)
        if rooms == old or not fits:
            with pytest.raises(ValueError):
                propose(rules, s, initiator, terms)
            continue
        affected = {t.source for t in terms}
        affected.update(
            p for p in s.order if s.players[p].room in {t.value for t in terms}
        )
        opened = propose(rules, s, initiator, terms)
        assert set(opened.talk["pending"]["participants"]) == affected
        result = unanimous(rules, opened)
        assert tuple(result.players[p].room for p in s.order) == rooms
        assert all(v.rent == 7 for v in result.players.values())
        accepted += 1
    assert accepted == 59
    for bad in ("R05", "R00", ""):
        with pytest.raises(ValueError):
            propose(rules, s, s.active, (Term("room", s.active, s.active, bad),))


def private_cycle(rules, s, order):
    """Each owner replaces a cash leg with a card they personally disclose."""
    targets = dict(zip(order, order[1:] + order[:1]))
    cards = {p: s.players[p].hand[0] for p in order}
    terms = {p: Term("cash", p, targets[p], i + 1) for i, p in enumerate(order)}
    opened = s
    for i in range(4):
        seller = next_party(opened) if i else order[0]
        terms[seller] = Term("hand", seller, targets[seller], cards[seller])
        previous = signature(opened) if i else None
        opened = propose(rules, opened, seller, tuple(terms.values()), previous)
        assert opened.talk["signed"] == [seller]
        if previous:
            with pytest.raises(ValueError):
                respond(opened, next_party(opened), previous, "accept")
    assert all(t.kind == "hand" for t in terms.values())
    final = unanimous(rules, opened)
    assert (
        final.actions == s.actions and final.active == s.active and final.used == s.used
    )
    for giver, recipient in targets.items():
        assert final.players[recipient].hand == [
            *s.players[recipient].hand[1:],
            cards[giver],
        ]
        assert final.players[recipient].cash == s.players[recipient].cash
    check(rules, final)


def test_all_private_card_cycles_across_windows(rules):
    for s in windows(rules):
        before = deepcopy(s)
        for order in permutations(s.order):
            private_cycle(rules, s, order)
        assert s == before


def test_barter_rejects_extra_disclosures_duplicate_cards_and_stale_claims(rules):
    for s in windows(rules):
        a, b, c, _ = s.order
        card = s.players[a].hand[0]
        leg = Term("hand", a, b, card)
        with pytest.raises(ValueError):
            propose(rules, s, a, (leg, Term("hand", a, c, card)))
        opening = propose(rules, s, a, (leg,))
        sig = signature(opening)
        with pytest.raises(ValueError):
            propose(rules, opening, b, (leg, Term("cash", c, a, 1)), sig)
        with pytest.raises(ValueError):
            respond(opening, c, sig, "accept")
        assert not legal_actions(rules, opening, a)
        refused = respond(opening, b, sig, "reject")
        assert refused.players == s.players and not refused.talk.get("pending")
        signed = respond(opening, b, sig, "accept")
        stolen = deepcopy(signed)
        stolen.players[a].hand.remove(card)
        stolen.players[c].hand.append(card)
        before = deepcopy(stolen)
        with pytest.raises(ValueError):
            commit(rules, stolen, sig)
        assert stolen == before
        result = commit(rules, signed, sig)
        with pytest.raises(ValueError):
            commit(rules, result, sig)


def test_barter_invalidates_rent_summary(rules):
    rent = windows(rules)[-1]
    split = default_rent(rules, rent)
    a, b, *_ = rent.order
    opened = propose(rules, rent, a, (Term("cash", a, b, 2),))
    with pytest.raises(ValueError):
        settle_month(rules, opened, {})
    changed = unanimous(rules, opened)
    with pytest.raises(ValueError):
        settle_month(rules, changed, {}, split)
    settled, rows = settle_month(rules, changed, {})
    assert settled.month == 2 and sum(v["paid"] for v in rows.values()) == 28


def coalition(rules):
    """Seed 394. A free sale, five big pieces and three shifts, all legal."""
    s = resolve(rules, setup(rules, 394), "P1", Action("Event", "O07#1"))
    for action in [
        Action("Play", "F35#2", "R09"),
        Action("Work"),
        Action("Play", "F25#1", "R06"),
        Action("Play", "F25#2", "R06"),
        Action("Work"),
        Action("Work"),
        Action("Play", "F45#1", "R07"),
        Action("Play", "F05#1", s.players["P4"].room),
    ]:
        p = s.active
        key = None
        if action.kind == "Work" and p == "P1":
            key = next(k for k in keys(rules, s, p, action) if k.room == "R09")
        s = resolve(rules, s, p, action, key=key, signature=p if key else "")
        s = resolve(rules, s, p, Action("End"))
    return s


@pytest.mark.parametrize("chosen", ["P1", "P3", "P4"])
def test_three_players_can_choose_a_month_one_winner(rules, chosen):
    s = coalition(rules)
    assert [score(rules, s, p) for p in s.order] == [4, 0, 8, 8]
    cash = (Term("cash", "P1", "P3", 3), Term("cash", "P1", "P4", 3))
    paid = unanimous(rules, propose(rules, s, "P1", cash))
    continuation, _ = settle_month(rules, paid, {})
    assert continuation.month == 2 and not continuation.winner
    gifts = tuple(
        Term("installed", owner, chosen, k)
        for k, (owner, _) in s.installed.items()
        if owner != chosen
    )
    deal = propose(rules, s, chosen, cash + gifts)
    assert set(deal.talk["pending"]["participants"]) == {"P1", "P3", "P4"}
    result = unanimous(rules, deal)
    assert result.spent_keys == ["R09"]
    assert result.players["P2"] == s.players["P2"]
    assert all(result.installed[k] == (chosen, x[1]) for k, x in s.installed.items())
    final, rows = settle_month(rules, result, {})
    assert (
        final.month == 1
        and final.winner == chosen
        and score(rules, final, chosen) == 20
    )
    assert sum(row["paid"] for row in rows.values()) == 28
