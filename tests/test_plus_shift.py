"""Moving after scoring uses the same two-bedroom exchange and a different stack job."""

import pytest
from mental_rental.plus import stage
from mental_rental.plus_seat import EXAMPLES, initial


def test_shift_scored_sun_before_moving():
    a = initial("shift", 1)
    h = stage(a, 3, "K1:6")
    assert h.vp[3] == 2 and h.cash[3] == 14
    assert h.piles["K"][-1] == a.beds[3][0] and h.beds[3][0] == a.piles["K"][0]
    keep = stage(a, 3, "K0:6")
    assert keep.vp == h.vp and keep.cash == a.cash and keep.beds == a.beds
    with pytest.raises(ValueError, match="matching sun"):
        stage(a, 3, "K2:6")
    assert a == initial("shift", 1)
    assert stage(a, 3, "S0:5").vp[3] == 0
    with pytest.raises(ValueError):
        stage(a, 3, "S3:5")


def test_shift_trade_before_suns_then_party():
    a = initial("shift", 1)
    h = stage(a, 3, "K1/-2@4x31:6")
    g = stage(h, 4, "K0:6")
    assert g.vp[3] == 2 and g.vp[4] == 1
    assert g.cash[3] == 16 and g.cash[4] == 20
    assert g.piles == h.piles
    with pytest.raises(ValueError, match="Swap is your job"):
        stage(h, 4, "K1:4")


def test_shift_samples_match_old_deals():
    for i, orig in enumerate(EXAMPLES, 1):
        a, b = initial("shift", i), initial("matched", orig)
        assert (a.seed, a.beds, a.piles, a.opener) == (
            b.seed,
            b.beds,
            b.piles,
            b.opener,
        )
    a = initial("matched", 3)
    assert stage(a, 3, "K2:6").vp[3] == 2
