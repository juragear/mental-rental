"""Market decisions for adaptive buyers and sellers on the same v4 deal."""

from copy import deepcopy

from mental_rental.bargaining import answer, buyer_rank, evaluate, observe, quote, sale
from mental_rental.model import setup
from mental_rental.negotiation import propose
from mental_rental.social import upgrade
from mental_rental.table import flatmates


def give(s, k, p, room=""):
    zones = [*s.decks.values(), *(v.hand for v in s.players.values())]
    next(zone for zone in zones if k in zone).remove(k)
    if room:
        s.installed[k] = (p, room)
    else:
        s.players[p].hand.append(k)


def test_price_for_a_last_action_purchase_includes_rent_and_installation():
    old = flatmates()
    s = setup(old, 3)
    p, q = s.order[:2]
    r = upgrade(old, [q])
    s.month = 12
    s.actions[q] = 1
    s.players[q].cash = 13
    k = "F03#2"
    assert r.cards[k].price == 4 and s.players[q].rent == 8
    give(s, "F42#2", p)
    give(s, "F33#1", p)
    assert evaluate(old, observe(old, s, q), p, k, 2)["delta"] > 0
    s.talk.update(counters=1, candidates=10)
    opened = propose(r, s, p, sale(p, q, k, 2))
    out, kind, detail = answer(r, opened, q, opened.talk["pending"])
    assert kind == "COUNTEROFFER_CREATED"
    assert out.talk["pending"]["terms"][1]["value"] == 1
    assert detail["evaluation"]["item_value"] == 0
    assert detail["counter"]["delta"] > 0
    s.actions[q] = 2
    assert evaluate(r, observe(r, s, q), p, k, 2)["delta"] > 0


def test_seller_withholds_final_lead_but_can_sell_to_trailer():
    old = flatmates()
    s = setup(old, 3)
    p, q, other, _ = s.order
    s.month = 12
    s.players[p].cash = 1
    s.players[q].cash = 14
    k = "F03#2"
    r = upgrade(old, [p])
    assert quote(old, observe(old, s, p), k, q, 14, 8) > 0
    assert quote(r, observe(r, s, p), k, q, 14, 8) == 0
    give(s, "F45#1", other, "R07")
    assert quote(r, observe(r, s, p), k, q, 14, 8) > 0
    assert observe(r, s, q) == observe(old, s, q)


def test_avoid_leader_and_ignore_hidden_material():
    r = upgrade(flatmates())
    s = setup(r, 3)
    p, q, leader, _ = s.order
    give(s, "F45#1", leader, "R07")
    before = deepcopy(s)
    view = observe(r, s, p)
    assert s == before
    assert buyer_rank(view, q, 4, 5) > buyer_rank(view, leader, 6, 5)
    a, b = s.players[q], s.players[leader]
    a.hand, b.hand = b.hand, a.hand
    for pile in s.decks.values():
        pile.reverse()
    assert observe(r, s, p) == view


def test_existing_goal_reduces_value_of_last_scoring_slot():
    r = upgrade(flatmates())
    s = setup(r, 3)
    p, q = s.order[:2]
    s.month = 12
    s.players[q].cash = 20
    s.actions[q] = 0
    k = "O07#1"
    give(s, k, p)
    give(s, "F21#1", q, "R06")
    assert evaluate(r, observe(r, s, q), p, k, 1)["item_value"] > 0
    give(s, "O04#1", q)
    give(s, "F41#1", q, "R08")
    assert evaluate(r, observe(r, s, q), p, k, 1)["item_value"] == 0
