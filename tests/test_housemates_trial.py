import pytest
from dataclasses import replace
from mental_rental import housemates_trial as t


def table(rotate: bool = True) -> t.Table:
    g = t.initial(1)
    g.rules = replace(
        g.rules, edition="housemates-1" + ("-rotate" if rotate else "-free")
    )
    t.funding(g)
    return g


@pytest.mark.parametrize("rotate", [False, True])
def test_next_week(rotate: bool) -> None:
    g = table(rotate)
    p = g.active
    for r in "KLSG":
        g = t.step(g, g.active, t.Move(r))
    assert g.vp[p] == 0
    t.funding(g)
    assert t.legal(g, g.active, t.previous(g, g.active)) is not rotate
    if rotate:
        with pytest.raises(ValueError):
            t.step(g, g.active, t.Move(t.previous(g, g.active)))


def test_selection_and_payment() -> None:
    g = table()
    a, b = g.order[:2]
    k = [u for u in t.EFFECT if t.DECK[u].day == "K"]
    g.beds[a] = k[:3]
    g.beds[b] = k[3:6]
    h = t.step(g, a, t.Move("K"))
    assert h.cash[a] == g.cash[a] + 4 and h.vp[a] == 0
    with pytest.raises(ValueError):
        t.step(h, b, t.Move("K", cards=(k[1], k[2])))
    with pytest.raises(ValueError):
        t.step(h, b, t.Move("K", cards=(k[0], k[1], k[3])))
    j = t.step(h, b, t.Move("K", 1, cards=(k[0], k[5])))
    assert (j.vp[a], j.vp[b]) == (3, 1)
    assert j.cash[b] == g.cash[b] + 3 and j.cash[a] == g.cash[a] + 5
    assert not t.legal(j, j.active, "K")


def test_money_and_no_match() -> None:
    g = table()
    a, b = g.order[:2]
    k = [u for u in t.EFFECT if t.DECK[u].day == "K"]
    g.beds[a] = k[:3]
    g.beds[b] = k[3:6]
    h = t.step(g, a, t.Move("K"))
    j = t.step(h, b, t.Move("K", cards=(k[2], k[3])))
    assert j.cash[a] == h.cash[a] + 8 and j.cash[b] == h.cash[b] + 7
    h = t.step(g, a, t.Move("S"))
    j = t.step(h, b, t.Move("S", cards=("", "")))
    assert j.cash[b] == g.cash[b] + 6 and j.vp == g.vp


@pytest.mark.parametrize("rotate", [False, True])
def test_trial(rotate: bool) -> None:
    g = t.play(1, rotate, 0)
    assert g == t.play(1, rotate, 0)
    assert g.result is not None
    assert max(len(e.get("cards", [])) for e in g.events) <= 2
