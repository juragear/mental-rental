"""An in-place trade keeps one physical instance and its history."""

from collections import Counter
from dataclasses import replace

import pytest

from mental_rental.card_trial import card_trial
from mental_rental.finished_rooms import Design, available, board, deal, use
from mental_rental.negotiation import Term, stage
from mental_rental.ownership_trial import title_sale, compensation
from mental_rental.room_run import simulate, start
from mental_rental.table import flatmates
from mental_rental.territory import Action

D = Design(target=16, private=2, private_step=1, base=20, increase=3)
KEY = "F17#1"


def kitchen(probe="title_v1"):
    r = start(card_trial(flatmates(), "refit"), D, {}, probe)
    s, _ = deal(r, 3)
    p, q = s.order[:2]
    for k in (KEY, "F16#1", "F18#1", "F02#1"):
        zones = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
        next(z for z in zones if k in z).remove(k)
        room = s.players[q].room if k == "F02#1" else "R05"
        s.installed[k] = q, room
    return r, s, p, q


def test_ownership_costs_a_token_and_keeps_the_same_item_and_month():
    r, s, p, q = kitchen()
    before = s.hash()
    b = board(r, s, D)
    spent = Counter({p: 1})
    t = title_sale(r, s, D, spent, q, p, KEY, 3, (q, p))
    after = board(r, t, D)
    assert t.installed[KEY] == (p, "R05")
    assert b.full == after.full == {"R05"} and b.rent == after.rent == 23
    assert b.leaders == after.leaders == {"R05": q}
    assert after.points[p] == b.points[p] + 2 and after.points[q] == b.points[q]
    assert (t.players[q].cash, t.players[p].cash) == (11, 5)
    assert t.active == s.active and t.actions == s.actions
    assert all(v.hand == s.players[i].hand for i, v in t.players.items())
    assert available(D, t, p, spent) == available(D, s, p, spent) - 1
    assert available(D, t, q, spent) == available(D, s, q, spent) + 1
    with pytest.raises(ValueError, match="Unavailable"):
        use(r, t, D, p, KEY, 0, spent, {KEY})
    assert s.hash() == before and spent == Counter({p: 1})
    assert r.scenario["table"]["secondhand"] is True
    old, _ = stage(r, s, (Term("installed", q, p, KEY), Term("cash", p, q, 3)))
    assert KEY in old.players[p].hand and KEY not in old.installed


def test_invalid_terms_are_atomic():
    r, s, p, q = kitchen()
    original = s.hash()
    for key, amount, consent in [
        (KEY, 3, (p,)),
        (KEY, 9, (q, p)),
        (KEY, 0, (q, p)),
        (KEY, True, (q, p)),
        (KEY, -1, (q, p)),
        ("unknown", 1, (q, p)),
        ("F02#1", 1, (q, p)),
    ]:
        with pytest.raises(ValueError):
            title_sale(r, s, D, Counter(), q, p, key, amount, consent)
    with pytest.raises(ValueError):
        title_sale(r, s, D, Counter({p: 5}), q, p, KEY, 2, (q, p))
    with pytest.raises(ValueError):
        title_sale(r, replace(s, seat=4), D, Counter(), q, p, KEY, 2, (q, p))
    t = title_sale(r, s, D, Counter(), q, p, KEY, 2, (q, p))
    with pytest.raises(ValueError):
        title_sale(r, t, D, Counter(), q, p, KEY, 2, (q, p))
    with pytest.raises(ValueError):
        title_sale(start(r, D, {}, "rooms"), s, D, Counter(), q, p, KEY, 2, (q, p))
    assert s.hash() == original


def test_restore_prices_only_the_approving_owners_furniture():
    r, s, p, q = kitchen("restore_v1")
    s.installed["F16#1"] = p, "R05"
    a = Action(
        "Play", "F14#1", "R05", returns=(KEY, "F16#1"), mode="agreed", approvals=(q,)
    )
    assert compensation(r, s, a) == 2
    assert compensation(start(r, D, {}, "space_bid"), s, a) == 1
    with pytest.raises(ValueError):
        compensation(r, None, a)
    with pytest.raises(ValueError):
        start(r, D, {p: "deny"}, "title_v1")


def test_in_place_deals_are_optional_and_replayable():
    r = card_trial(flatmates(), "refit")
    log, again = [], []
    one = simulate(r, 1610010, D, {}, log, "space_title_v1")
    assert one == simulate(r, 1610010, D, {}, again, "space_title_v1")
    assert log == again
    turns = [e for m in log[1:] for e in m["events"] if "action" in e]
    assert len(turns) == 8 * one["months"]
    quotes = [e["title_offer"] for e in turns if "title_offer" in e]
    assert {a["accepted"] for a in quotes} == {True, False}
    assert all(a["amount"] <= a["budget"] for a in quotes if a["accepted"])
    assert "market_probe" not in r.scenario
