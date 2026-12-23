from collections import Counter
from copy import deepcopy
import pytest
from mental_rental.moving import (
    Game,
    Room,
    CARDS,
    ITEMS,
    setup,
    view,
    inspect_rent,
    place,
    clean,
    order,
    bill,
    sell,
    inspect_ability,
    raid,
    replace_plan,
    audit,
)
from mental_rental.moving_effects import activate
from mental_rental.moving_policy import legal
from mental_rental.moving_trial import play, turn


def fixture(k: str) -> Game:
    g = setup(5)
    g.hands = [ITEMS * 2 for _ in range(4)]
    g.rooms = [
        Room("1E", ["DVD"]),
        Room("2E"),
        Room("", dirty=True),
        Room("6L"),
        Room("2E"),
        Room("3E"),
    ]
    g.owns = [[k, "9G"], ["3G"], ["1G"], ["4G"]]
    g.waste = ["DVD"]
    g.ip = [4, 5, 6, 7]
    g.seen = {"3G"}
    return g


@pytest.mark.parametrize("k", sorted(CARDS))
def test_all_abilities(k):
    g = fixture(k)
    if k == "1L":
        g.owns[1] = ["2E"]
        g.seen = {"2E"}
    if k == "2L":
        g.rooms[0] = Room("2E")
    if k == "20L":
        g.rooms[0] = Room("2E")
    assert legal(view(g, 0), k)
    activate(g, 0, k, 0)
    assert k in g.seen and min(g.cash + g.ip) >= 0
    assert any(e["event"] == "activate" and e["card"] == k for e in g.logs)
    assert sum(g.cash) == 32 + g.income


def test_pay_and_finish():
    g = fixture("3L")
    activate(g, 0, "3L", 0)
    assert g.ip == [6, 5, 6, 5]
    g.rooms[0] = Room("1E")
    place(g, 0, 0, "DVD")
    place(g, 1, 0, "Projector")
    place(g, 2, 0, "Popcorn")
    assert g.rooms[0].dirty and "1E" in g.owns[2] and bill(g) == 52
    with pytest.raises(ValueError):
        place(g, 3, 0, "DVD")
    clean(g, 3, 0)
    assert bill(g) == 44 and g.rooms[0].card


def test_money_and_checks():
    g = fixture("4E")
    activate(g, 0, "4E", 0)
    assert g.cash[0] == 19
    activate(g, 1, "4E", 0, 2)
    assert g.cash[:2] == [21, 17]
    g.hands[1] = []
    with pytest.raises(ValueError):
        activate(g, 1, "4E", 0)
    with pytest.raises(ValueError):
        activate(g, 2, "9G", 0)
    with pytest.raises(ValueError):
        sell(g, 2, 3, "Pizza", 10)
    with pytest.raises(ValueError):
        inspect_rent(g, [-1] * 4, [1] * 4)


def test_inspection_gate():
    g = setup(5)
    g.ip = [15, 0, 0, 0]
    g.cash = [24, 20, 20, 20]
    fail = inspect_rent(g, [4, 10, 10, 10], [4, 12, 10, 10])
    assert not fail.result and fail.strikes == 1 and fail.cash[0] == 20
    assert inspect_rent(g, [4, 12, 10, 10], [4, 12, 10, 10]).result == "Mina"
    assert not inspect_rent(g, [5, 11, 10, 10], [5, 11, 10, 10]).result
    g.week = 10
    assert inspect_rent(g, [2] * 4, [2] * 4).result == "Timeout"
    g.strikes = 2
    assert inspect_rent(g, [0] * 4, [0] * 4).result == "Eviction"


def test_ties_and_privacy():
    g = setup(421)
    g.ip = [15] * 4
    g.cash = [29] * 4
    assert inspect_rent(g, [9] * 4, [9] * 4).result == "Frankie"
    v = view(g, 0)
    g.hands[1] = []
    g.owns[1] = []
    g.cash[1] = 100
    g.rooms[0].card = g.rooms[0].card[:-1] + "E"
    assert view(g, 0) == v


def test_replay():
    g = setup(301100)
    before = deepcopy(g.logs)
    turn(g, g.opener)
    assert g.logs == before
    for seed in range(301100, 301103):
        a = play(seed)
        assert a.logs == play(seed).logs
        audit(a)
        assert Counter(e["event"] for e in a.logs)["end"] == 8 * a.week
        for e in a.logs:
            if e["event"] == "rent":
                ps = [
                    x["seat"]
                    for x in a.logs
                    if x["event"] == "turn" and x["week"] == e["week"]
                ]
                assert ps == order(e["opener"]) * 2


@pytest.mark.parametrize("p", [0, 1])
def test_downsize(p):
    g = fixture("19G")
    g.seen.add("19G")
    g.hands[p] = ["Pizza", "Pizza", "Blanket"]
    before = deepcopy(g.hands)
    assert not legal(view(g, p), "19G")
    with pytest.raises(ValueError):
        activate(g, p, "19G", 0)
    assert g.hands == before
    g.hands[p].append("DVD")
    assert legal(view(g, p), "19G")
    activate(g, p, "19G", 0)
    assert g.hands[p] == ["Pizza"]
    assert g.ip[p] == 5 + p
    assert set(g.waste[-3:]) == {"Pizza", "Blanket", "DVD"}


def test_garden_rewards():
    g = fixture("3L")
    g.rooms[2] = Room("1E")
    cash, points = g.cash.copy(), g.ip.copy()
    g.waste = ["Projector", "Drinks"]
    count = len(g.hands[0])
    place(g, 0, 2, "DVD")
    place(g, 1, 2, "Projector")
    assert g.cash == cash and g.waste == ["Drinks"]
    assert len(g.hands[0]) == count + 1
    assert g.ip[:2] == [points[0], points[1] + 1]
    place(g, 2, 2, "Popcorn")
    assert "1E" in g.owns[2] and g.rooms[2].dirty
    assert (g.cash[2], g.ip[2]) == (cash[2], points[2])


def test_lounge_rewards():
    g = fixture("3L")
    g.rooms[0] = Room("1E")
    place(g, 0, 0, "DVD")
    assert g.ip == [4, 5, 6, 7]
    assert len(g.hands[0]) == 2 * len(ITEMS) + 2
    place(g, 1, 0, "Projector")
    assert g.ip == [4, 6, 6, 6]


def test_kitchen():
    g = fixture("3L")
    g.rooms[1] = Room("1E")
    g.hands[3] = ["Pizza"]
    g.hands[0] = ["DVD"]
    place(g, 0, 1, "DVD")
    assert not g.hands[3] and "Pizza" in g.hands[0]
    place(g, 1, 1, "Projector")
    assert g.cash == [8, 11, 8, 5]
    g.cash[3] = 2
    raid(g, 1, 3, 1)
    assert g.cash == [8, 13, 8, 0]
    raid(g, 1, 3, 0)
    assert not g.hands[3]
    with pytest.raises(ValueError):
        raid(g, 1, 1, 0)


def test_garage_and_laundry():
    g = fixture("3L")
    g.rooms[3] = Room("1E")
    place(g, 0, 3, "DVD")
    place(g, 1, 3, "Projector")
    assert g.cash == [11, 13, 8, 8]
    size = len(g.hands[0])
    place(g, 0, 4, "Guitar")
    assert len(g.hands[0]) == size + 1
    before = [r.card for r in g.rooms]
    new = g.stack[-1]
    place(g, 1, 4, "Speakers")
    assert g.rooms[1].card == new and g.stack[0] == before[1]
    for r in (2, 3, 4):
        with pytest.raises(ValueError):
            replace_plan(g, r)
    place(g, 1, 4, "Microphone")
    assert g.rooms[4].dirty
    clean(g, 0, 4)
    assert g.rooms[4].need()


def test_bathroom():
    g = fixture("3L")
    g.rooms[5] = Room("1E")
    g.hands[0] = ["DVD", "Pizza", "Pizza"]
    place(g, 0, 5, "DVD")
    assert g.waste[-2:] == ["Pizza", "Pizza"] and len(g.hands[0]) == 3
    place(g, 1, 5, "Projector")
    assert view(g, 1).private == ((3, "4G"),)
    assert not view(g, 2).private and "4G" not in g.seen
    with pytest.raises(ValueError):
        inspect_ability(g, 1, 3, "3G")
    with pytest.raises(ValueError):
        activate(g, 2, "4G", 3, 1)
    activate(g, 1, "4G", 3, 1)
    assert "4G" in g.seen
    place(g, 2, 5, "Popcorn")
    assert g.rooms[5].dirty and "1E" in g.owns[2]


def test_six_rooms_and_empty_discard():
    g = setup(301100)
    assert len(g.rooms) == 6
    audit(g)
    g = fixture("3L")
    g.waste = []
    g.rooms[2] = Room("1E")
    n = len(g.hands[0])
    place(g, 0, 2, "DVD")
    assert len(g.hands[0]) == n
    with pytest.raises(ValueError):
        place(g, 0, 6, "DVD")
