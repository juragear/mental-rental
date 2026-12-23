"""The combined edition must price a real, playable exchange before revealing rent."""

import pytest

from mental_rental.plus import stage, start
from mental_rental.plus_seat import initial, view


def test_counter_shows_incremental_reward_and_never_scores_host_twice():
    g = start(253202, "porch-8", 3)
    with pytest.raises(ValueError, match="matching sun"):
        stage(g, 3, "K2:8")
    host = stage(g, 3, "K1/-2@2x21:8")
    assert "P2+1sun+0moon cash+10" in view(host, 2)
    counter = stage(host, 2, "?-3x23")
    receipt = "P3+0sun+0moon cash-3 P2+0sun+0moon cash+11"
    assert receipt in view(counter, 3)
    yes = stage(counter, 3, "yes")
    assert receipt in view(yes, 2)
    with pytest.raises(ValueError, match="Swap is your job"):
        stage(yes, 2, "K3:8")
    joined = stage(yes, 2, "K0:8")
    assert host.vp == joined.vp == {1: 0, 2: 0, 3: 2, 4: 0}
    assert joined.cash == {1: 6, 2: 17, 3: 11, 4: 6}
    assert joined.due(4) == "visit" and joined.due(2) == "-"


@pytest.mark.parametrize("last,strikes", [(7, 1), (8, 0)])
def test_public_receipts_only_after_all_four_envelopes(last, strikes):
    g = initial("open", 1)
    assert g.rules.rent == 32 and initial("call", 1).rules.rent == 24
    assert g.seed == 254100 and initial("open", 30).seed == 254129
    g.cash = dict.fromkeys(g.order, 12)
    for p, r in enumerate("KLGS", 1):
        g = stage(g, p, r + "0:8")
    old = view(g, 4)
    for p in (1, 2, 3):
        g = stage(g, p, "8")
        assert view(g, 4) == old
    g = stage(g, 4, str(last))
    assert g.strikes == strikes and g.week == 2 and g.opener == 2
    receipt = f"last 8,8,8,8 paid 8,8,8,{last}"
    assert receipt in view(g, 2)
    for p, r in zip(g.order, "KLGS"):
        g = stage(g, p, r + "0:8")
    assert receipt in view(g, 1)
