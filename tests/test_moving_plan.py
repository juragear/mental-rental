from dataclasses import replace
import pytest
from mental_rental.moving import (
    BUDGET,
    FINISH,
    PLANNER,
    TIER3,
    VERSION,
    Room,
    place,
    setup,
    view,
    audit,
)
from mental_rental.moving_plan import (
    memory,
    route,
    willingness,
    savings,
    target,
    rental,
)
from mental_rental.moving_policy import Choice
from mental_rental.moving_trial import play
from mental_rental.moving_live import Table


@pytest.mark.parametrize("variant", [VERSION, PLANNER, FINISH, BUDGET, TIER3])
def test_scoring_and_identical_setup(variant):
    base = setup(301100)
    g = setup(301100, variant)
    assert g.rooms == base.rooms and g.hands == base.hands and g.owns == base.owns
    for r in range(6):
        g.rooms[r] = Room("1E", ["DVD", "Projector"])
        g.hands[0].append("Popcorn")
        place(g, 0, r, "Popcorn")
        assert g.ip[0] == ((r + 1) if variant in (TIER3, FINISH) else 0)
        assert g.rooms[r].dirty and g.owns[0][-1] == "1E"
    game = play(301100, variant)
    audit(game)
    assert game.logs == play(301100, variant).logs


@pytest.mark.parametrize("r", [0, 2])
def test_tier_two_and_invalid_variant(r):
    g = setup(2, TIER3)
    g.ip[1] = 5
    g.rooms[r] = Room("1E", ["DVD"])
    g.hands[0].append("Projector")
    place(g, 0, r, "Projector")
    assert g.ip == [0, 5, 0, 0]
    with pytest.raises(ValueError):
        setup(2, "unsupported")


def test_forecast_and_memory():
    g = setup(301100, TIER3)
    g.rooms[1] = Room("1E", ["DVD"])
    g.hands[0] = ["Projector", "Popcorn"]
    h = memory(g, 0)
    v = view(g, 0)
    score, follow = route(v, 1, h)
    assert follow == "Popcorn"
    assert score > route(replace(v, hand=("Projector",)), 1, h)[0]
    assert not route(v, 1, replace(h, last=True))[1]
    g.hands[1] = ["Pizza"]
    g.cash[2] = 999
    assert view(g, 0) == v
    assert savings(replace(v, week=10)) > savings(v)
    assert willingness(v, h, 1, "Projector", 1) == (-1, "reserve")
    assert target(v, h) == 1
    g.record(3, "cash_theft", victim=0, amount=1)
    assert target(v, memory(g, 0)) == 3


def test_leader_refusal():
    g = setup(301100, TIER3)
    g.seen.add("8G")
    g.ip[0] = 13
    assert not rental(g, view(g, 0), Choice(1, "activate", card="8G", owner=2, cost=2))
    assert g.logs[-1]["reason"] == "block"


def test_live_consent_and_privacy():
    t = Table()
    assert "Community lunch" not in t.info(0)
    with pytest.raises(ValueError):
        t.submit(1, "work")
    t.submit(0, "offer Jules 3 Drinks;work")
    t.submit(1, "accept 1;use 11L Pizza Kit")
    assert t.game.cash == [13, 11, 8, 8]
    t.submit(3, "refuse")
    assert t.bonus == 1
    t.submit(1, "pass")
    while t.overflow == 1:
        t.submit(1, "discard " + t.game.hands[1][-1].replace(" ", "_"))
    for p in [2, 3, 0, 1, 2, 3]:
        t.submit(p, "work")
    before = t.info(1)
    t.submit(0, "rent 0")
    assert t.info(1) == before
    for p in [1, 2, 3]:
        t.submit(p, "rent 12")
    assert t.game.week == 2 and t.game.strikes == 0
