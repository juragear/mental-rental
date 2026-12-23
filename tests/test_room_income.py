"""A controlled room earns one extra dollar per occupied slot."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.engine import Action, check, resolve
from mental_rental.model import setup
from mental_rental.planner import project, visible
from mental_rental.pricing import job_value
from mental_rental.room_bots import negotiate_key
from mental_rental.table import house
from mental_rental.territory import keys


WORK = Action("Work")
JOB = Action("Event", "O21#1")


@pytest.fixture
def r():
    rules = house()
    rules.scenario["table"]["room_income"] = True
    rules.scenario["jobs"]["max_fee"] = 16
    return rules


def take(s, card):
    zones = [*s.decks.values(), *(v.hand for v in s.players.values())]
    next(z for z in zones if card in z).remove(card)


def kitchen(r, occupied, *, own=False):
    s = setup(r, 39)
    p, q, other, _ = s.order
    large = "F14#1" if occupied > 1 else "F11#1"
    take(s, large)
    s.installed[large] = (p if own else q, "R05")
    if occupied == 3:
        take(s, "F11#2")
        s.installed["F11#2"] = (other, "R05")
    take(s, JOB.card)
    s.players[p].hand.append(JOB.card)
    check(r, s)
    return s, p, q


@pytest.mark.parametrize("occupied", [1, 2, 3])
def test_every_shift_split_matches_income_and_public_projection(r, occupied):
    s, p, q = kitchen(r, occupied)
    s.players[p].cash = 0
    before = deepcopy(s)
    offers = keys(r, s, p, WORK)
    assert [k.fee for k in offers] == list(range(8 + occupied + 1))
    for key in offers:
        assert key.reward == occupied
        after = resolve(r, s, p, WORK, key=key, signature=q)
        preview, _ = project(r, visible(s, p), p, WORK, key)
        assert (
            after.players[p].cash == preview.players[p].cash == 8 + occupied - key.fee
        )
        assert after.players[q].cash == preview.players[q].cash == 8 + key.fee
        assert after.actions[p] == 1
        assert not keys(r, after, p, WORK) and not keys(r, after, p, JOB)
    assert s == before


def test_controller_keeps_whole_shift_and_uncontrolled_room_cannot_pay(r):
    s, p, q = kitchen(r, 1, own=True)
    (key,) = keys(r, s, p, WORK)
    assert key.fee == 0
    assert resolve(r, s, p, WORK, key=key, signature=p).players[p].cash == 17
    take(s, "F11#2")
    s.installed["F11#2"] = (q, "R05")
    assert not keys(r, s, p, WORK)
    with pytest.raises(ValueError):
        resolve(r, s, p, WORK, key=key, signature=p)
    assert resolve(r, s, p, WORK).players[p].cash == 16


def test_work_bonus_is_in_shift_pot_but_not_contract(r):
    s, p, q = kitchen(r, 3)
    take(s, "O04#1")
    s.active_events.append("O04#1")
    assert resolve(r, s, p, WORK).players[p].cash == 19
    for action, payout in [(WORK, 14), (JOB, 16)]:
        offers = keys(r, s, p, action)
        assert [k.fee for k in offers] == list(range(payout + 1))
        after = resolve(r, s, p, action, key=offers[-1], signature=q)
        assert after.players[p].cash == 8 and after.players[q].cash == 8 + payout
        assert after.actions[p] == (1 if action == WORK else 2)


@pytest.mark.parametrize(
    "action,bad", [(WORK, 12), (JOB, 17), (WORK, -1), (JOB, True), (WORK, 2.0)]
)
def test_invalid_fee_or_stale_key_cannot_move_cash(r, action, bad):
    s, p, q = kitchen(r, 3)
    original = deepcopy(s)
    key = keys(r, s, p, action)[0]
    with pytest.raises(ValueError):
        resolve(r, s, p, action, key=replace(key, fee=bad), signature=q)
    with pytest.raises(ValueError):
        resolve(r, s, p, action, key=key, signature=p)
    assert s == original


def test_contract_split_accounts_for_free_turn_needs_and_trust(r):
    s, p, q = kitchen(r, 3)
    split, lines = negotiate_key(r, s, p, JOB)
    assert split.fee == 8 and "$5" in lines[0] and "$8" in lines[1]
    assert (split, lines) == negotiate_key(r, visible(s, p), p, JOB)
    assert negotiate_key(r, s, p, WORK)[0].fee == 1
    s.players[q].cash = 0
    assert negotiate_key(r, s, p, JOB)[0].fee == 9
    assert negotiate_key(r, s, p, WORK)[0] is None
    s.actions[q] = 0
    assert negotiate_key(r, s, p, WORK)[0].fee == 2
    s.memory["ties"] = {q + p: 1, p + q: 1}
    assert negotiate_key(r, s, p, WORK)[0].fee == 2
    s.players[q].cash = 8
    assert negotiate_key(r, s, p, JOB)[0].fee == 7
    s.memory["ties"][q + p] = -1
    assert negotiate_key(r, s, p, JOB)[0] is None


def test_own_room_beats_equivalent_guest_counter(r):
    s, p, q = kitchen(r, 3)
    take(s, "F21#1")
    s.installed["F21#1"] = (p, "R06")
    assert negotiate_key(r, s, p, WORK)[0].room == "R05"
    s.actions[q] = s.players[q].cash = 0
    key, lines = negotiate_key(r, s, p, WORK)
    assert key.room == "R06" and "I’ll pass." in lines


def test_owner_values_room_income_displaced_by_contract(r):
    values = []
    for occupied in (1, 2, 3):
        s, p, _ = kitchen(r, occupied, own=True)
        values.append(job_value(r, s, p, JOB.card, p))
        s.month = 12
        s.seat = 1
        assert s.active == p
        s.actions[p] = 0
        assert job_value(r, s, p, JOB.card, p) > 0
        s.spent_keys.append("R05")
        assert job_value(r, s, p, JOB.card, p) == 0
    assert values[0] > values[1] > values[2]


def test_legacy_shift_keeps_flat_wage_and_fee_cap():
    r = house()
    for occupied in (1, 2, 3):
        s, p, q = kitchen(r, occupied)
        offers = keys(r, s, p, WORK)
        assert [k.fee for k in offers] == [0, 1, 2, 3]
        assert all(k.reward == 2 for k in offers)
        assert negotiate_key(r, s, p, JOB)[0].fee == 2
