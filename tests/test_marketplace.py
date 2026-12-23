import pytest
from mental_rental.marketplace import initial, stage, PRICE
from mental_rental.house_rules import PLAYERS, initial as old
from mental_rental.market_seat import view
from mental_rental.plus import DECK


def paid():
    g = initial(4)
    for p in PLAYERS:
        g = stage(g, p, "p8")
    before = view(g, 2)
    for p in PLAYERS:
        g = stage(g, p, "8")
        if p == 1:
            assert before == view(g, 2)
    return g


def test_deals():
    for i in range(1, 31):
        a, b = initial(i), old(i)
        assert (a.seed, a.opener, a.beds, a.piles) == (
            b.seed,
            b.opener,
            b.beds,
            b.piles,
        )
    assert set(PRICE) == set(DECK) and set(PRICE.values()) == {4, 6, 8, 10, 12}


@pytest.mark.parametrize(
    "room,pay,host", [("K", 6, 0), ("L", 3, 1), ("S", 6, 0), ("G", 3, 0)]
)
def test_party(room, pay, host):
    g = paid()
    star = next(u for u, c in DECK.items() if c.day == room and c.reward == "*")
    money = next(u for u, c in DECK.items() if c.day == room and c.reward == "$")
    g.beds[1] = [star] * 3
    g.beds[2] = [money] * 3
    g = stage(stage(g, 1, room + "/0"), 2, room)
    assert g.cash[1] == g.cash[2] == 6 + pay + 6
    assert g.vp[1] == 6 + host and g.vp[2] == 3
    with pytest.raises(ValueError):
        stage(g, 3, room)


def test_garden_and_garage():
    g = paid()
    a = stage(g, 1, "G2b/1")
    assert a.beds[1][1] == g.piles["G"][1] and a.piles["G"][0] == g.piles["G"][0]
    assert a.cash[1] == 9 and a.vp[1] == sum(DECK[u].day == "G" for u in g.beds[1])
    a.cash[2] = 20
    b = stage(a, 2, "M3K/1")
    assert b.cash[2] == 20 + PRICE[a.beds[2][2]] // 2 - PRICE[a.piles["K"][0]]
    assert b.vp[2] == 0
    c = stage(stage(stage(b, 3, "?M/0"), 2, "yes"), 3, "M")
    assert c.cash[3] == 6
    g.cash[1] = 0
    g.beds[1][0] = "F02#1"
    for cmd in ("M1K", "K1", "G3S", "M3a", "S2b", "M/0@1"):
        with pytest.raises(ValueError):
            stage(g, 1, cmd)
