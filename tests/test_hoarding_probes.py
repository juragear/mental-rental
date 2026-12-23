"""Each diagnostic changes only the named choice in the refit simulator."""

from collections import Counter
from dataclasses import replace

import pytest

from mental_rental.card_trial import card_trial
from mental_rental.finished_rooms import Design, board, deal, legal, stage
from mental_rental.room_market import PROBES, bargain, offer, personal
from mental_rental.room_policy import Month, can_ask, quote_space, space
from mental_rental.room_run import start, simulate
from mental_rental.table import flatmates

D = Design(target=16, private=2, private_step=1, base=20, increase=3)


def trial(pricing):
    return start(card_trial(flatmates(), "refit"), D, {}, pricing)


def test_only_enabled_for_requested_refit_probe():
    v1 = card_trial(flatmates(), "luxury")
    for probe in PROBES:
        with pytest.raises(ValueError):
            start(v1, D, {}, probe)
        selected = trial(probe)
        assert selected.scenario["market_probe"] == probe
        assert "market_probe" not in start(selected, D, {}, "rooms").scenario
    with pytest.raises(ValueError):
        start(card_trial(flatmates(), "refit"), D, {"P1": "deny"}, "space_bid")


def test_discounts_are_independent():
    r = trial("rooms")
    s, _ = deal(r, 0)
    b = board(r, s, D)
    me = "P4"
    item = "F24#2"
    keep = trial("seller_stock")
    assert personal(keep, s, D, b, me, item, selling=True) == 1
    assert (
        personal(keep, s, D, b, me, item)
        == personal(r, s, D, b, me, item, selling=True)
        == 0
    )
    firm = trial("seller_distress")
    assert offer(firm, s, D, b, me) == offer(r, s, D, b, me)
    s.players[me].rent = 9
    assert offer(r, s, D, b, me) == ("F17#1", "P3", 4, 3)
    assert offer(firm, s, D, b, me) == ("F17#1", "P3", 5, 4)


def test_tie_and_retry():
    r = trial("rooms")
    s, _ = deal(r, 0)
    b = board(r, s, D)
    assert offer(r, s, D, b, "P4") == ("F17#1", "P3", 5, 4)
    assert offer(trial("rotate_buyer"), s, D, b, "P4") == ("F17#1", "P1", 5, 4)
    s, _ = deal(r, 4)
    before = s.hash()
    rows = []
    assert bargain(r, s, D, rows) is s
    assert [a["type"] for a in rows] == ["OFFER_CREATED", "OFFER_REJECTED"]
    extra = []
    t = bargain(trial("next_seller"), s, D, extra)
    assert extra[:2] == rows and sum(a["type"] == "TRADE_COMMITTED" for a in extra) == 1
    assert "F16#1" in t.players["P3"].hand and before == s.hash()


def test_paid_consent_without_challenge():
    r = trial("space_bid")
    s, _ = deal(r, 3)
    p, q, u, _ = s.order
    for k, owner in [("F11#1", q), ("F13#1", u), ("F12#1", p)]:
        zones = [s.decks["furnishings"], *(v.hand for v in s.players.values())]
        next(z for z in zones if k in z).remove(k)
        if owner == p:
            s.players[p].hand.append(k)
        else:
            s.installed[k] = (owner, "R05")
    # Fill the last slot so all three owners are tied.
    key = "F17#1"
    next(z for z in zones if key in z).remove(key)
    s.installed[key] = (p, "R05")
    actions = legal(r, s, D, Counter())
    a = next(x for x in actions if x.card == "F12#1" and x.returns == ("F11#1",))
    assert a.approvals == (q,) and can_ask(r, a, actions)
    assert not can_ask(trial("rooms"), a, actions)
    assert not can_ask(r, replace(a, approvals=(q, u)), actions)
    assert not can_ask(r, a, [*actions, replace(a, mode="challenge", approvals=())])
    before = s.hash()
    _, fee = space(r, s, D, p, a, Month(), {})
    t = stage(r, s, D, a, Counter(), a.approvals, fee)
    assert fee == quote_space(r, a, board(r, s, D), board(r, t, D)) == 4
    assert t.players[q].cash == 12 and t.players[p].cash == 2
    assert s.hash() == before
    with pytest.raises(ValueError):
        stage(r, s, D, a, Counter(), a.approvals, 9)


@pytest.mark.parametrize("probe", PROBES)
def test_public_run_with_unchanged_deal(probe):
    r = card_trial(flatmates(), "refit")
    log = []
    result = simulate(r, 1610000, D, {"P2": "hold"}, log, probe)
    assert log[0]["pricing"] == probe and not result.get("soldP2")
    assert result["opening"] == deal(trial("rooms"), 1610000)[1]
    assert "market_probe" not in r.scenario
