"""A second-hand furnishing changes hands packed. It scores only when installed."""

from copy import deepcopy

import pytest

from mental_rental.engine import (
    Action,
    check,
    collect,
    goal_options,
    legal_actions,
    owned,
    resolve,
    score,
    settle_month,
)
from mental_rental.household import Exchange, consent, default_rent, propose_rent
from mental_rental.ledger import operations, reduce_event, verify_household
from mental_rental.model import setup
from mental_rental.negotiation import Term, commit, next_party, propose, respond
from mental_rental.table import house, table
from mental_rental.territory import control, keys, slots


@pytest.fixture
def packed():
    rules = table(haggle=True)
    rules.scenario["table"]["secondhand"] = True
    return rules


MURAL = "F13#2"
KITCHEN = "R05"
SALE = (Term("installed", "P3", "P1", MURAL), Term("cash", "P1", "P3", 4))


def accept_all(r, offer):
    signature = offer.talk["pending"]["digest"]
    while p := next_party(offer):
        offer = respond(offer, p, signature, "accept")
    return commit(r, offer, signature)


def place(s, k, p, room):
    piles = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    next(pile for pile in piles if k in pile).remove(k)
    s.installed[k] = p, room


def mural(r):
    s = setup(r, 14013)
    place(s, MURAL, "P3", KITCHEN)
    check(r, s)
    return s


def test_old_edition_keeps_piece_in_room():
    r = table(haggle=True)
    s = mural(r)
    after = accept_all(r, propose(r, s, "P3", SALE))
    assert after.installed[MURAL] == ("P1", KITCHEN)
    assert MURAL not in after.players["P1"].hand
    assert score(r, after, "P1") == 3


def test_sell_now_install_later(packed):
    s = mural(packed)
    before = deepcopy(s)
    assert score(packed, s, "P3") == 3
    assert control(packed, s, KITCHEN) == "P3"
    after = accept_all(packed, propose(packed, s, "P3", SALE))
    assert before == s
    assert (after.players["P3"].cash, after.players["P1"].cash) == (12, 4)
    assert MURAL not in after.installed
    assert not owned(after, "P3") and not slots(packed, after, KITCHEN)
    assert MURAL in after.players["P1"].hand
    assert control(packed, after, KITCHEN) is None
    assert not keys(packed, after, "P1", Action("Work"))
    assert all(score(packed, after, p) == 0 for p in s.order)
    assert after.actions == s.actions and not after.used
    installed = resolve(packed, after, "P1", Action("Play", MURAL, KITCHEN))
    assert installed.actions["P1"] == 1 and installed.players["P1"].cash == 0
    assert installed.used and MURAL not in installed.players["P1"].hand
    assert control(packed, installed, KITCHEN) == "P1"
    assert score(packed, installed, "P1") == 3


def test_spent_key_and_spent_action_stay_spent(packed):
    s = mural(packed)
    job = Action("Work")
    key = next(k for k in keys(packed, s, "P1", job) if not k.fee)
    worked = resolve(packed, s, "P1", job, key=key, signature="P3")
    bought = accept_all(packed, propose(packed, worked, "P1", SALE))
    assert bought.spent_keys == [KITCHEN] and bought.used
    assert legal_actions(packed, bought, "P1") == [Action("End")]
    with pytest.raises(ValueError):
        resolve(packed, bought, "P1", Action("Play", MURAL, KITCHEN))
    while bought.round == 1:
        p = bought.active
        if not bought.used:
            bought = resolve(packed, bought, p, job)
        bought = resolve(packed, bought, p, Action("End"))
    placed = resolve(packed, bought, "P1", Action("Play", MURAL, KITCHEN))
    assert control(packed, placed, KITCHEN) == "P1"
    assert placed.spent_keys == [KITCHEN] and not keys(packed, placed, "P2", job)


def test_sale_cannot_be_duplicated_forwarded_or_forced(packed):
    s = mural(packed)
    before = deepcopy(s)
    for other in (
        Term("installed", "P3", "P2", MURAL),
        Term("installed", "P1", "P2", MURAL),
        Term("hand", "P1", "P2", MURAL),
        Term("access", "P3", "P1", MURAL),
        Term("cash", "P1", "P2", 5),
    ):
        with pytest.raises(ValueError):
            propose(packed, s, "P1", SALE + (other,))
    opened = propose(packed, s, "P3", SALE)
    sig = opened.talk["pending"]["digest"]
    with pytest.raises(ValueError):
        commit(packed, opened, sig)
    refused = respond(opened, "P1", sig, "reject")
    assert refused.installed == s.installed and refused.players == s.players
    assert s == before


def test_pack_at_rent_does_not_supply_a_goal_or_marker(packed):
    s = setup(packed, 394)
    item = "F25#1"
    place(s, item, "P3", "R06")
    while s.active:
        s = resolve(packed, s, s.active, Action("Work"))
        s = resolve(packed, s, s.active, Action("End"))
    terms = (Term("installed", "P3", "P1", item),)
    old = default_rent(packed, s)
    after = accept_all(packed, propose(packed, s, "P3", terms))
    with pytest.raises(ValueError):
        settle_month(packed, after, {}, old)
    with pytest.raises(ValueError, match="Ineligible claim"):
        settle_month(packed, after, {"P1": "O07#1"})
    final, _ = settle_month(packed, after, {})
    assert final.month == 2 and not owned(final, "P1")
    assert item in final.players["P1"].hand and score(packed, final, "P1") == 0


def test_no_free_installation_even_by_trading_back(packed):
    s = mural(packed)
    bought = accept_all(packed, propose(packed, s, "P3", SALE))
    terms = (Term("hand", "P1", "P3", MURAL),)
    after = accept_all(packed, propose(packed, bought, "P1", terms))
    assert MURAL in after.players["P3"].hand and not after.installed
    assert not control(packed, after, KITCHEN)
    with pytest.raises(ValueError, match="Stale owner"):
        propose(packed, after, "P3", SALE)


def test_house_buyer_needs_fresh_permission_to_use_sellers_bedroom():
    rules = house()
    s = setup(rules, 14013)
    card = "F03#1"
    room = s.players["P4"].room
    place(s, card, "P4", room)
    offer = propose(rules, s, "P4", (Term("installed", "P4", "P1", card),))
    after = accept_all(rules, offer)
    assert card not in after.installed and card in after.players["P1"].hand
    action = Action("Play", card, room, approvals=("P4",))
    with pytest.raises(ValueError):
        resolve(rules, after, "P1", action)
    restored = resolve(rules, after, "P1", action, ("P4",))
    assert restored.installed[card] == ("P1", room)


def test_house_purchase_with_all_six_markers_out_requires_reuse():
    rules = house()
    s = mural(rules)
    for k, room in (
        ("F11#1", "R05"),
        ("F21#1", "R06"),
        ("F31#1", "R09"),
        ("F41#1", "R07"),
        ("F41#2", "R08"),
        ("F01#1", s.players["P1"].room),
    ):
        place(s, k, "P1", room)
    check(rules, s)
    bought = accept_all(rules, propose(rules, s, "P3", SALE[:1]))
    assert len(owned(bought, "P1")) == 6
    choices = [a for a in legal_actions(rules, bought, "P1") if a.card == MURAL]
    assert {a.returns for a in choices} == {(k,) for k in owned(bought, "P1")}
    with pytest.raises(ValueError):
        resolve(rules, bought, "P1", Action("Play", MURAL, KITCHEN))


GOAL = "O07#1"


def living_room(r):
    """P1 holds Clearance sale. Both P1 and P3 meet its Décor condition."""
    s = setup(r, 394)
    for k, p in (("F21#1", "P1"), ("F21#2", "P3")):
        place(s, k, p, "R06")
    check(r, s)
    return s


def to_rent(r, s):
    while s.active:
        s = resolve(r, s, s.active, Action("Work"))
        s = resolve(r, s, s.active, Action("End"))
    return s


def gift(r, s, giver="P1", receiver="P3", card=GOAL):
    return accept_all(r, propose(r, s, giver, (Term("hand", giver, receiver, card),)))


@pytest.mark.parametrize("enabled", [False, True])
def test_action_trade_scores_at_rent_but_rent_trade_waits(enabled):
    r = table(haggle=True)
    r.scenario["table"]["rent_hand"] = enabled
    start = living_room(r)
    early = to_rent(r, gift(r, start))
    assert GOAL in goal_options(r, early, "P3")
    scored, _ = settle_month(r, early, {"P3": GOAL})
    assert scored.players["P3"].banked == [GOAL]
    late = gift(r, to_rent(r, start))
    if not enabled:
        original, _ = settle_month(r, late, {"P3": GOAL})
        assert original.players["P3"].banked == [GOAL]
        return
    assert late.memory["arrivals"] == [GOAL]
    with pytest.raises(ValueError, match="Ineligible claim"):
        settle_month(r, late, {"P3": GOAL})
    next_month, _ = settle_month(r, late, {})
    assert "arrivals" not in next_month.memory
    assert GOAL in next_month.players["P3"].hand
    later, _ = settle_month(r, to_rent(r, next_month), {"P3": GOAL})
    assert later.players["P3"].banked == [GOAL]


def test_returned_opportunity_stays_face_down_until_after_scoring():
    r = table(haggle=True)
    r.scenario["table"]["rent_hand"] = True
    s = to_rent(r, living_room(r))
    assert GOAL in goal_options(r, s, "P1")
    returned = gift(r, gift(r, s), "P3", "P1")
    assert reduce_event(s, operations(s, returned)) == returned
    assert GOAL in returned.players["P1"].hand
    assert returned.memory["arrivals"] == [GOAL]
    with pytest.raises(ValueError, match="Ineligible claim"):
        settle_month(r, returned, {"P1": GOAL})
    assert "arrivals" not in s.memory


def test_rent_agreement_also_marks_arrivals_and_preserves_older_cards():
    r = table(haggle=True)
    r.scenario["table"]["rent_hand"] = True
    start = living_room(r)
    place(start, "F16#1", "P3", "R05")
    s = to_rent(r, gift(r, start, "P4", "P3", "O21#1"))
    parties = (Exchange("P1", "P3", GOAL), Exchange("P1", "P3", "F38#1"))
    bill = propose_rent(r, s, "P1", {p: 7 for p in s.order}, parties)
    for p in s.order[1:]:
        bill = consent(s, bill, p)
    preview, _ = collect(r, s, bill)
    assert preview.memory["arrivals"] == [GOAL] and "arrivals" not in s.memory
    assert GOAL in preview.players["P3"].hand and GOAL not in goal_options(
        r, preview, "P3"
    )
    with pytest.raises(ValueError, match="Ineligible claim"):
        settle_month(r, s, {"P3": GOAL}, bill)
    final, facts = settle_month(r, s, {"P3": "O21#1"}, bill)
    verify_household(r, s, final, facts)
    forged = deepcopy(facts)
    forged["P3"]["goal"] = GOAL
    with pytest.raises(ValueError, match="Ineligible claim"):
        verify_household(r, s, final, forged)
    assert final.players["P3"].banked == ["O21#1"]
    assert "arrivals" not in final.memory
    assert {"F38#1", GOAL}.issubset(final.players["P3"].hand)
    assert GOAL in goal_options(r, final, "P3")
