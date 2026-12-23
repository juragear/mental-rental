from collections import Counter
from copy import deepcopy
import pytest
from mental_rental.bedroom import setup, settle, steal, place, plan
from mental_rental.bedroom_deck import CROSS, HOUSE, alternative, LABELS


def ready(r, n):
    g = setup(1, CROSS)
    g.plans[r] = n
    g.vp = [8, 1, 0, 10]
    for p, s in zip([0, 1, 2], plan(g, r)[1].split()):
        g.hands[p].append(s)
        g = place(g, p, r, s)
    return g


def test_each_side_and_item_distribution():
    use = Counter()
    for r, room in enumerate(CROSS.rooms):
        for n, (name, recipe) in enumerate(room):
            g = ready(r, n)
            label, v, c = alternative(CROSS, name)
            use.update((s, v) for s in recipe.split())
            assert settle(g, r, [1, 0, 4, 0], [0, 0, 8, 0]).vp == [9, 1, 4, 10]
            before = deepcopy(g)
            if v > 0:
                t = settle(g, r, [1, 0, v - 1, 0], [0, c, 0, 0], alternate=True)
                assert t.vp == [9, 1, v - 1, 10]
                with pytest.raises(ValueError):
                    steal(g, r, 0, [0, c, 0, 0])
            else:
                t = steal(g, r, 3, [0, c, 0, 0])
                assert t.vp == [8, 1, 3, 7]
                assert steal(g, r, 1, [0, c, 0, 0]).vp == [8, 0, 1, 10]
                with pytest.raises(ValueError):
                    settle(g, r, [0, 0, 5, 0], [0, c, 0, 0], alternate=True)
            assert t.log[-1]["twist"] == label and not t.boards[r] and g == before
    assert use == Counter((s, v) for s in LABELS for v in (-3, 4, 6))


@pytest.mark.parametrize(
    "victim,cash",
    [
        (2, [0, 0, 6, 0]),
        (4, [0, 0, 6, 0]),
        (False, [0, 0, 6, 0]),
        (0, [0, 0, 8, 0]),
        (0, [0, 0, 0, 6]),
    ],
)
def test_illegal_theft(victim, cash):
    g = ready(0, 0)
    g.vp[2] = 5
    with pytest.raises(ValueError):
        steal(g, 0, victim, cash)
    g.rules = HOUSE
    with pytest.raises(ValueError):
        steal(g, 0, 0, [0, 0, 6, 0])
