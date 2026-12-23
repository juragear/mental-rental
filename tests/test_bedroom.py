from copy import deepcopy
import pytest
from mental_rental.bedroom import (
    setup,
    place,
    settle,
    transfer,
    rent,
    winner,
    play,
    ITEMS,
)
from collections import Counter


def test_resolution():
    g = setup(1)
    g.plans[0] = 0
    for p, s in enumerate(["DVD", "popcorn", "projector"]):
        g.hands[p].append(s)
        g = place(g, p, 0, s)
    g.promises[0, "DVD"] = 2
    before = deepcopy(g)
    for cut in [[0, 0, 4, 0], [1, 1, 2, 1], [-1, 1, 5, 0]]:
        with pytest.raises(ValueError):
            settle(g, 0, cut, [0, 0, 8, 0])
    t = settle(g, 0, [0, 0, 5, 0], [0, 8, 0, 0])
    assert t.vp[2] == 5 and t.cash[1] == 22 and t.trust[0][2] == -3
    assert g == before and not t.boards[0]
    assert settle(g, 0, [1, 2, 2, 0], [0, 0, 8, 0]).trust[0][2] == 0


def test_ownership():
    g = setup(2)
    g.plans = [0] * 4
    g.hands[0].append("speakers")
    t = transfer(g, 1, 0, "speakers", 2)
    assert t.cash[:2] == [16, 12]
    with pytest.raises(ValueError):
        transfer(g, 1, 0, "speakers", 15)
    with pytest.raises(ValueError):
        place(t, 1, 0, "speakers")
    x = place(t, 1, 1, "speakers")
    with pytest.raises(ValueError):
        place(x, 0, 2, "speakers", 1)
    assert not place(x, 1, 2, "speakers", 1).boards[1]


def test_loss():
    g = setup(3)
    with pytest.raises(ValueError):
        rent(g, [15] * 4, [0] * 4)
    for _ in range(3):
        g = rent(g, [0] * 4, [8] * 4)
    assert winner(g) == -1


def test_replay():
    for i in range(255300, 255330):
        g = play(i)
        assert g == play(i)
        assert Counter(
            g.deck + sum(g.hands, []) + [v for b in g.boards for v in b]
        ) == Counter(ITEMS * 8)
        assert min(g.cash) >= 0
        assert sum(g.vp) == 5 * sum(e["kind"] == "finish" for e in g.log)
        assert sum(g.cash) == 56 + 24 * g.week + 8 * sum(g.vp) // 5 - sum(
            sum(e["paid"]) for e in g.log if e["kind"] == "rent"
        )
