"""Two ways to contest a Laundry, from both seats' public information."""

from copy import deepcopy
from dataclasses import replace

from mental_rental.engine import Action, check, legal_actions
from mental_rental.model import setup
from mental_rental.planner import visible
from mental_rental.simulation import ask_first
from mental_rental.social import favour, upgrade
from mental_rental.space_bots import recapture_risk
from mental_rental.table import flatmates


def laundry():
    r = flatmates()
    s = setup(r, 42)
    p, q, other, _ = s.order
    piles = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
    for k, owner in (("F44#1", q), ("F47#1", other), ("F44#2", p), ("F41#1", p)):
        next(cards for cards in piles if k in cards).remove(k)
        if owner == p:
            s.players[p].hand.append(k)
        else:
            s.installed[k] = owner, "R08"
    s.players[p].cash = 13
    check(r, s)
    a = Action("Play", "F44#2", "R08", mode="challenge", returns=("F44#1",))
    assert a in legal_actions(r, s, p)
    return r, s, p, q, a


def test_challenger_can_withhold_a_dollar_that_finances_the_next_attack():
    r, s, p, q, a = laundry()
    s.players[q].cash = 4
    options = legal_actions(r, s, p)
    assert ask_first(upgrade(r, [q]), s, p, a, options)[1] == 1
    assert ask_first(upgrade(r, [p]), s, p, a, options) == (a, 0, [])
    s.strikes = 2
    assert ask_first(upgrade(r), s, p, a, options)[1] == 1


def test_defender_can_hold_out_against_a_rising_rival_or_protect_the_lease():
    r, s, p, q, a = laundry()
    s.players[p].cash = 12
    options = legal_actions(r, s, p)
    assert ask_first(upgrade(r, [p]), s, p, a, options)[1] == 1
    move, paid, lines = ask_first(upgrade(r, [q]), s, p, a, options)
    assert move == a and not paid and "declined" in lines[1]
    favour(s, q, p, -1)
    s.strikes = 2
    assert ask_first(upgrade(r, [q]), s, p, a, options)[1] == 1


def test_exposure_depends_on_public_control_wallet_and_remaining_actions():
    r, s, p, q, a = laundry()
    assert recapture_risk(r, s, p, a) == 0
    r = upgrade(r)
    risk = recapture_risk(r, s, p, a)
    assert risk > 0
    small = replace(a, card="F41#1")
    assert small in legal_actions(r, s, p) and recapture_risk(r, s, p, small) == 0
    s.players[q].cash = 4
    assert recapture_risk(r, s, p, a) == 0
    s.month = 12
    s.players[q].cash = 20
    s.actions[q] = 0
    assert recapture_risk(r, s, p, a) == 0


def test_repeat_reversal_is_costlier_without_inspecting_other_hands():
    r, s, p, q, a = laundry()
    r = upgrade(r)
    risk = recapture_risk(r, s, p, a)
    s.memory["returns"] = {a.room: [s.month, p, q, a.card, a.returns[0]]}
    before = deepcopy(s)
    repeated = recapture_risk(r, s, p, a)
    assert repeated > risk
    board = visible(s, p)
    assert recapture_risk(r, board, p, a) == repeated
    options = legal_actions(r, s, p)
    assert ask_first(r, s, p, a, options) == ask_first(r, board, p, a, options)
    assert before == s
