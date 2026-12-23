"""The rent marker scores only after a paid final bill."""

import pytest
from mental_rental.plus import start, stage


def at_rent(scores, edition="porch-13", week=7):
    g = start(101, edition, 1)
    g.vp = dict(enumerate(scores, start=1))
    g.cash = dict.fromkeys(g.cash, 14)
    g.promises = dict.fromkeys(g.cash, 8)
    g.week = week
    return g


def pay(g, amounts):
    for p in (3, 1, 4, 2):
        g = stage(g, p, str(amounts[p - 1]))
    return g


@pytest.mark.parametrize("gap,win", [(0, 2), (1, 2), (2, 2), (3, 1)])
def test_lease_value_and_final_tiebreak(gap, win):
    scores = (20, 20 - gap, 12, 13)
    a = at_rent(scores)
    b = pay(a, (8, 10, 6, 8))
    assert b.result == win
    assert b.history[-1]["lease_holder"] == 2 and b.history[-1]["lease_value"] == 2
    assert list(b.vp.values()) == [20, 22 - gap, 12, 13]
    assert tuple(a.vp.values()) == scores and not a.bids
    if gap:
        old = pay(at_rent(scores, "porch-9"), (8, 10, 6, 8))
        assert old.result == 1 and list(old.vp.values()) == list(scores)


def test_tied_payment_clockwise_after_starter_and_early_bill():
    a = at_rent((19, 18, 15, 10))
    first = pay(a, (9, 9, 7, 7))
    assert first.opener == 2 and first.result is None and first.vp == a.vp
    b = pay(at_rent((19, 18, 15, 10), week=10), (9, 9, 7, 7))
    assert b.result == 2 and b.vp[2] == 20


def test_no_lease_after_eviction():
    g = at_rent((22, 21, 20, 19))
    with pytest.raises(ValueError):
        stage(g, 2, "15")
    end = pay(g, (8, 10, 6, 7))
    assert end.result == 0 and g.vp == end.vp and "lease_holder" not in end.history[-1]
