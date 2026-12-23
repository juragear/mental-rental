import pytest
from mental_rental.capacity import trial, variant, cost, visit
from mental_rental.table import house
from mental_rental.model import setup
from mental_rental.engine import Action
from collections import Counter


def test_pool():
    r = house()
    n = r.config["ownership_tokens_per_player"]
    a = trial(r, 42, 4, 2)
    assert a == trial(r, 42, 4, 2)
    assert a["opening"] == trial(r, 42, 8, 4)["opening"]
    assert r.config["ownership_tokens_per_player"] == n
    with pytest.raises(ValueError):
        variant(r, 0)


def test_spending():
    r = variant(house(), 4)
    s = setup(r, 42)
    p = s.order[0]
    for move in ("Work", "Draw"):
        assert cost(r, s, p, Action(move)) == 0
    assert cost(r, s, p, Action("Play")) == 1
    with pytest.raises(ValueError):
        cost(r, s, p, Action("Reclaim"))
    k = s.decks["furnishings"][0]
    s.installed[k] = (p, s.players[p].room)
    assert cost(r, s, p, Action("Play", returns=(k,))) == 0
    used = set()
    cash = s.players[p].cash
    for _ in range(2):
        visit(r, s, p, used, 2, Counter())
    assert s.players[p].cash == cash + 2
