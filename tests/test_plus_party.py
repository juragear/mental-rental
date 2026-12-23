"""A shared party pays stars to both players and cash only to the owner."""

import pytest
from mental_rental.plus import stage, start
from mental_rental.plus_seat import view


@pytest.mark.parametrize("edition, points", [("porch-8", (1, 2)), ("porch-9", (2, 3))])
def test_swap_adds_a_shared_moon_to_the_guest(edition, points):
    # P1 swaps their Kitchen sun for P2's second card, receiving a Lounge cash moon.
    # P2 got P1's Lounge star, and the exchange was their paying job.
    a = start(254100, edition, 1)
    b = stage(a, 1, "L0/0@2x22:8")
    c = stage(b, 2, "L0:8")
    assert (c.vp[1], c.vp[2]) == points
    assert c.cash[1] == 10 and c.cash[2] == 18
    assert f"P2+1sun+{c.vp[2] - 1}moon cash+12" in view(b, 2)
    assert a.beds == b.beds and a.vp == b.vp


def test_stars_belong_to_neither_outsiders_nor_solo_visitors():
    a = start(254100, "porch-9", 1)
    b = stage(a, 1, "L0:8")
    assert b.vp == a.vp and b.cash == a.cash
    c = stage(b, 2, "L1:8")
    assert c.vp == {1: 2, 2: 3, 3: 0, 4: 0}
    assert c.cash == {1: 6, 2: 22, 3: 6, 4: 6}
    with pytest.raises(ValueError, match="Full"):
        stage(c, 3, "L0:8")
