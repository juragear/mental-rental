from copy import deepcopy
import pytest
from mental_rental.moving import (
    FIVE,
    TIER3,
    CARDS,
    ITEMS,
    Room,
    setup,
    audit,
    view,
    inspect_rent,
)
from mental_rental.moving_effects import activate
from mental_rental.moving_five import DECK, TEXT, Move, execute, options
from mental_rental.moving_trial import play
from mental_rental.five_live import FiveTable


def sample(k):
    g = setup(301100, FIVE)
    g.hands = [ITEMS * 2 for _ in range(4)]
    g.owns = [[k, "9E"], ["1G"], ["2G"], ["3G"]]
    g.ip = [1, 0, 0, 0]
    g.waste = ITEMS.copy()
    g.rooms = [
        Room("1E"),
        Room("4E"),
        Room("2G", ["Guitar", "Speakers"]),
        Room("15E"),
        Room("", dirty=True),
        Room("3E"),
    ]
    return g


@pytest.mark.parametrize("k", sorted(TEXT))
def test_reworked(k):
    g = sample(k)
    v = view(g, 0)
    assert " IP" in CARDS[k]["Text"] and " IP" not in DECK[k]["Text"]
    assert options(v, k)
    assert v == view(g, 0)
    activate(g, 0, k, 0)
    assert g.ip == [len(x) - 1 for x in g.owns]
    assert sum(g.ip) == 1 + sum(e["event"] == "finish" for e in g.logs)
    assert min(g.cash) >= 0


def test_five_boundary():
    g = setup(8, FIVE)
    assert g.ip == [0] * 4 and len(g.owns[0]) == 1
    g.cash = [29] * 4
    g.owns[0].extend(g.stack.pop() for _ in range(4))
    assert not inspect_rent(g, [9] * 4, [9] * 4).result
    g.owns[0].append(g.stack.pop())
    assert inspect_rent(g, [9] * 4, [9] * 4).result == "Mina"
    assert not inspect_rent(g, [10, 9, 9, 9], [9] * 4).result
    assert not inspect_rent(g, [8] * 4, [9] * 4).result


def test_invalid():
    g = sample("6G")
    g.cash[0] = 3
    before = deepcopy(g.hands)
    assert not options(view(g, 0), "6G")
    with pytest.raises(ValueError):
        execute(g, 0, "6G", Move(0, "DVD"), 1)
    assert g.hands == before
    with pytest.raises(ValueError):
        execute(g, 0, "missing", Move(), 1)
    assert all(" IP" not in c["Text"] for c in DECK.values())
    assert len(DECK) == len(CARDS) == 60


def test_lunch_guest():
    t = FiveTable()
    t.submit(0, "work")
    t.submit(1, "work")
    t.submit(2, "use 8G Pizza Kit")
    assert t.bonus == 2
    t.submit(2, "play Garden")
    assert t.bonus == 3
    t.submit(3, "play Laundry")
    assert t.turn == 3 and sum(t.game.ip) == 0
    audit(t.game)


def test_rerun():
    for variant in (TIER3, FIVE):
        g = play(301100, variant)
        assert g.logs == play(301100, variant).logs
        audit(g)


def test_guest_must_play_after_accepting():
    t = FiveTable()
    g = t.game
    idx = g.stack.index("20G")
    g.stack[idx], g.owns[0][0] = g.owns[0][0], g.stack[idx]
    t.submit(0, "use 20G Jules")
    t.submit(1, "join")
    with pytest.raises(ValueError):
        t.submit(1, "pass")
    t.submit(1, "play Garage")
    t.submit(0, "pass")
    assert g.cash[:2] == [4, 15] and t.turn == 1


def test_five_visibility():
    t = FiveTable()
    assert "Community lunch" not in t.info(0)
    assert "Community lunch" in t.info(2)
    assert "2 IP" not in t.info(2)
    assert "5E" not in t.info(1)
    assert not any(None in c for c in CARDS.values())


@pytest.mark.parametrize("accept", [True, False])
def test_duet_consent(accept):
    t = FiveTable()
    g = t.game
    idx = g.stack.index("10L")
    g.stack[idx], g.owns[0][0] = g.owns[0][0], g.stack[idx]
    t.submit(0, "use 10L Jules")
    assert t.bonus == 1 and g.rooms[3].placed == []
    if accept:
        t.submit(1, "play Garage")
        assert t.bonus == 0
        t.submit(0, "pass")
    else:
        t.submit(1, "pass")
        assert not g.rooms[3].placed
    assert t.turn == 1 and t.bonus == -1
