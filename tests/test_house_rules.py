"""House Rules 1. Cross-check the physical deal and all settlement paths."""

from copy import deepcopy
import pytest
from mental_rental.house_rules import PLAYERS, Table, initial, stage
from mental_rental.house_seat import view
from mental_rental.plus import DECK
from mental_rental.plus_seat import initial as earlier


def pay(g: Table, amount: int = 8) -> Table:
    for p in PLAYERS:
        g = stage(g, p, "p8")
    for p in PLAYERS:
        g = stage(g, p, str(amount))
    return g


def visit_table() -> Table:
    return pay(initial(4))


def test_same_deals_and_strict_range():
    for i in range(1, 31):
        a, b = initial(i), earlier("lastcall", i)
        assert (a.seed, a.opener, a.beds, a.piles) == (
            b.seed,
            b.opener,
            b.beds,
            b.piles,
        )
        assert set(a.cash.values()) == {14}
    for i in (0, 31):
        with pytest.raises(ValueError):
            initial(i)


def test_sealed_before_any_visit():
    g = initial(1)
    for p in PLAYERS:
        g = stage(g, p, "p8")
    for cmd in ("K1", "15", "-1", "8 bluff", "say hi", "?4/2"):
        with pytest.raises(ValueError):
            stage(g, 1, cmd)
    h = stage(g, 1, "12")
    assert view(h, 2) == view(g, 2)
    with pytest.raises(ValueError):
        stage(h, 1, "7")
    for p in [2, 3, 4]:
        h = stage(h, p, "7")
    assert h.opener == 1 and h.active == 1 and h.strikes == 0
    assert h.cash == {1: 2, 2: 7, 3: 7, 4: 7}
    assert not h.sealed


def test_promise_false_and_third_miss():
    g = initial(1)
    for week in range(1, 4):
        g = pay(g, 0)
        assert g.strikes == week
        if week < 3:
            for q, r in zip(g.order, "KLGS"):
                g = stage(g, q, r + "0")
    assert g.result == 0 and not g.visits
    with pytest.raises(ValueError):
        stage(g, 1, "K0")


def test_final_week_tolerates_one_miss_and_uses_cash():
    g = initial(1)
    g.week = 10
    g = pay(g, 5)
    assert g.strikes == 1 and g.opener == 2 and set(g.cash.values()) == {9}
    g.vp = {p: 10 for p in PLAYERS}
    g.cash[3] += 1
    for q, r in zip(g.order, "KLGS"):
        g.vp[q] -= sum(DECK[u].day == r for u in g.beds[q])
        g = stage(g, q, r + "0")
    assert g.result == 3 and set(g.vp.values()) == {10}
    assert len([e for e in g.events if e["kind"] == "rent"]) == 1


def test_counter_and_consent():
    g = stage(visit_table(), 1, "K0/1@3")
    old = deepcopy(g)
    for p, cmd in [(2, "K0"), (3, "K0"), (3, "?K/1"), (2, "?K/7"), (2, "?K/-7")]:
        with pytest.raises(ValueError):
            stage(g, p, cmd)
    assert old == g
    g = stage(g, 2, "?K/1x12")
    g = stage(g, 1, "=3x12")
    g = stage(g, 2, "=2")
    g = stage(g, 1, "yes")
    assert g.cash[1] == 8 and g.cash[2] == 4
    with pytest.raises(ValueError):
        stage(g, 2, "L0")
    g = stage(g, 2, "K0")
    assert g.visits["K"] == [1, 2] and g.active == 3
    assert g.events[-1]["price"] == 2
    with pytest.raises(ValueError):
        stage(g, 3, "K0")


def test_refusal_keeps_everything_and_other_options():
    g = stage(visit_table(), 1, "K0")
    before = deepcopy(g)
    g = stage(g, 2, "?K/3x11")
    g = stage(g, 1, "no")
    assert g.beds == before.beds and g.cash == before.cash
    assert g.active == 2 and g.offer is None
    g = stage(g, 1, "K/-2@2")
    assert stage(g, 2, "K0").events[-1]["price"] == -2
    assert stage(g, 2, "L0").visits["L"] == [2]


def test_trade_in_rent_talk_and_off_turn():
    g = initial(4)
    card = g.beds[3][1]
    before = deepcopy(g)
    g = stage(g, 4, "?3/2x12")
    h = stage(g, 3, "yes")
    assert h.beds[4][0] == card and h.cash[4] == 12 and h.cash[3] == 16
    assert g.beds == before.beds and g.cash == before.cash
    h = pay(h)
    h = stage(h, 2, "?3/-1")
    h = stage(h, 3, "yes")
    assert h.cash[2] == 7 and h.active == 1
    for cmd in ("?1/2", "?3/0", "?3/0x14", "?5/1", "?S/2", "yes"):
        with pytest.raises(ValueError):
            stage(h, 1, cmd)


def test_wage_on_scored_card_after_swap_and_split_moons():
    g = visit_table()
    g.beds[1] = ["F11#2", "F15#1", "F24#1"]
    g.beds[2] = ["F07#1", "F01#1", "F19#1"]
    g.piles["K"][0] = "F04#1"
    g = stage(g, 1, "K0/1x11")
    h = stage(g, 2, "K1")
    assert h.events[-1]["suns"] == 2 and h.events[-1]["moved"] == "F11#2"
    assert h.events[-1]["stars"] == {1: 1, 2: 2}
    assert h.vp == {1: 2, 2: 4, 3: 0, 4: 0}
    assert h.cash == {1: 11, 2: 17, 3: 6, 4: 6}
    keep = stage(g, 2, "K0")
    assert keep.cash[2] == 9
    with pytest.raises(ValueError):
        stage(g, 2, "K2")


def test_clockwise_tie_after_opener_and_end_trigger():
    g = visit_table()
    g.vp[2] = 20
    for q, r in zip(g.order, "KLGS"):
        assert g.result is None
        g.vp[q] = 21 - sum(DECK[u].day == r for u in g.beds[q])
        g = stage(g, q, r + "0")
    assert g.result == 2


def test_swapped_away_card_revokes_stale_terms():
    g = stage(visit_table(), 1, "K0/1x21@4")
    g = stage(g, 4, "?2/0x22")
    g = stage(g, 2, "yes")
    assert "K" not in g.doors and g.active == 2
    h = stage(g, 1, "K/1@24")
    h = stage(h, 1, "K/!")
    with pytest.raises(ValueError):
        stage(h, 2, "K0")
    with pytest.raises(ValueError):
        stage(h, 2, "K/0")
    h = stage(h, 1, "K/0")
    assert stage(h, 2, "K0").visits["K"] == [1, 2]


def test_public_offer_never_touches_uninvolved_player():
    g = stage(visit_table(), 1, "K0/0")
    offer = stage(g, 2, "?K/-1x21")
    with pytest.raises(ValueError):
        stage(offer, 3, "yes")
    with pytest.raises(ValueError):
        stage(offer, 2, "yes")
    with pytest.raises(ValueError):
        stage(offer, 1, "=10x22")
    h = stage(offer, 1, "=2x12")
    h = stage(h, 2, "no")
    assert g.beds == h.beds and g.cash == h.cash
    assert h.doors == g.doors
    assert stage(h, 2, "K0").events[-1]["price"] == 0
