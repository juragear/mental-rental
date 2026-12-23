"""Every matching moon divides one point and a tip. Scores belong to the new owner."""

import pytest
from mental_rental.plus import DECK, EDITIONS, ROOMS, party_rewards, start, stage


@pytest.mark.parametrize("room", ROOMS)
def test_a_party_pays_both_sides_of_every_card(room):
    rules = EDITIONS["porch-12"]
    for key, card in DECK.items():
        own = party_rewards(rules, room, [key], [])
        other = party_rewards(rules, room, [], [key])
        if room != card.night:
            assert own == other == (0, 0)
        elif card.reward == "*":
            assert own == (1, 0) and other == (0, 2)
        else:
            assert own == (0, 2) and other == (1, 0)


def test_each_visit_does_one_job_and_the_new_card_pays_for_the_party():
    g = start(254100, "porch-12", 1)
    a = stage(g, 1, "L0/0@2x12:4")
    assert a.cash[1] == 6 and a.vp[1] == 0
    with pytest.raises(ValueError):
        stage(a, 2, "L1:8")
    b = stage(a, 2, "L0:8")
    assert [DECK[c].code for c in b.beds[1]] == ["SL$", "KL*", "GK*"]
    assert [DECK[c].code for c in b.beds[2]] == ["LK*", "SL*", "KL$"]
    assert (b.vp[1], b.vp[2]) == (2, 3)
    assert (b.cash[1], b.cash[2]) == (10, 18)
    assert a.beds == g.beds and a.vp == g.vp
    assert b.piles == a.piles
