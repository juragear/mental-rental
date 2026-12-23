from copy import deepcopy

import pytest

from mental_rental.elegant import elegant, restore
from mental_rental.engine import (
    Action,
    control,
    legal_actions,
    resolve,
    score,
    submit_turn,
)
from mental_rental.jobs import jobs
from mental_rental.model import setup, UTILITY_OPS
from mental_rental.simulation import simulate, replay
from mental_rental.social import rent_history, trust
from mental_rental.territory import keys, remember


def give(s, k, p, room=None):
    for pile in [*s.decks.values(), *(x.hand for x in s.players.values())]:
        if k in pile:
            pile.remove(k)
            if room:
                s.installed[k] = (p, room)
            else:
                s.players[p].hand.append(k)
            return
    raise AssertionError(k)


def test_same_opening_inert_furnishings_and_isolation():
    old = jobs()
    before = deepcopy(old)
    r = elegant()
    a, b = setup(r, 34), setup(old, 34)
    assert old == before and a.game_id != b.game_id
    assert (a.order, a.players, a.decks, a.layout) == (
        b.order,
        b.players,
        b.decks,
        b.layout,
    )
    assert len([k for k in r.cards if k.startswith("F")]) == 70
    for k, c in r.cards.items():
        if c.rooms:
            assert c.effect == {"op": "printed"}
            assert c.vp == (1 if c.id in UTILITY_OPS else old.cards[k].vp)
        else:
            assert c == old.cards[k]
    p = a.active
    give(a, "F03#1", p, a.players[p].room)
    give(a, "F03#2", p, a.players[p].room)
    assert score(r, a, p) == 4
    assert not keys(r, a, p, Action("Work"))


@pytest.mark.parametrize(
    "room,item",
    [("R05", "F11"), ("R06", "F21"), ("R07", "F41"), ("R08", "F41"), ("R09", "F31")],
)
def test_every_shared_key_is_identical(room, item):
    r = elegant()
    s = setup(r, 18)
    p, q = s.order[:2]
    give(s, item + "#1", q, room)
    a = Action("Work")
    before = deepcopy(s)
    offers = keys(r, s, p, a)
    assert [k.fee for k in offers] == [0, 1, 2, 3]
    assert all(k.reward == 3 and not k.nearby for k in offers)
    assert not keys(r, s, p, Action("Draw", mode="furnishings"))
    with pytest.raises(ValueError):
        resolve(r, s, p, a, key=offers[2], signature=p)
    t = submit_turn(
        r, s, {}, "shift", p, (a, Action("End")), key=offers[2], signature=q
    )
    assert s == before
    assert t.players[p].cash == 13 and t.players[q].cash == 8
    assert t.players[p].hand == s.players[p].hand and t.actions[p] == 1
    assert not keys(r, t, q, a)
    remember(r, t, ())
    assert len(keys(r, t, q, a)) == 1
    give(t, item + "#2", p, room)
    assert control(r, t, room) is None and not keys(r, t, q, a)


def test_play_returns_a_token_in_same_step():
    r = elegant()
    s = setup(r, 12)
    p = s.active
    for code, room in [
        ("11", "05"),
        ("12", "05"),
        ("21", "06"),
        ("31", "09"),
        ("41", "07"),
        ("42", "08"),
    ]:
        give(s, "F" + code + "#1", p, "R" + room)
    give(s, "F03#1", p)
    options = legal_actions(r, s, p)
    assert {a.kind for a in options} <= {"Work", "Draw", "Play", "Event"}
    swap = next(
        a
        for a in options
        if a.card == "F03#1" and a.returns == ("F11#1",) and not a.approvals
    )
    t = resolve(r, s, p, swap)
    assert t.actions[p] == 1 and len(t.installed) == 6
    assert "F11#1" in t.players[p].hand and "F03#1" in t.installed
    assert legal_actions(r, t, p) == [Action("End")]


def test_betrayal_is_a_memory_not_a_rule_penalty():
    r = elegant()
    s = setup(r, 12)
    p, q, other, _ = s.order
    give(s, "F11#1", p, "R05")
    options = keys(r, s, q, Action("Work"))
    remember(r, s, (q,))
    rent_history(s, {p: {"paid": 5}, q: {"paid": 6}}, (q,))
    assert not s.distrust and trust(s, p, q) < 0 and trust(s, other, q) == 0
    assert keys(r, s, q, Action("Work")) == options


def test_replay_and_contract_guard(tmp_path):
    r = elegant()
    path = tmp_path / "run.jsonl"
    g = simulate(12, r, ledger=path)
    assert g.final == replay(path, r).states[-1]
    assert all(
        not x["utilities"] and x["intent"]["mode"] != "controller" for x in g.turns
    )
    assert sum(t["kind"] == "reveal" for t in g.reveals) <= 12
    with pytest.raises(ValueError):
        replay(path, jobs())
    with pytest.raises(ValueError):
        elegant(shifts=False)
    with pytest.raises(ValueError):
        restore("invalid")


def test_diagnostic_feature_isolation():
    r = elegant()
    assert restore("shifts").cards == r.cards
    assert restore("shifts").scenario["jobs"]["shifts"]["R09"]["draw"] == "furnishings"
    for feature, category in [("decor", "Décor"), ("utility", "Amenity")]:
        restored = restore(feature)
        assert restored.scenario["jobs"] == r.scenario["jobs"]
        assert all(
            (c != r.cards[k]) == (c.category == category)
            for k, c in restored.cards.items()
        )
