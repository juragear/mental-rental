from dataclasses import replace
import pytest
from mental_rental.engine import Action, submit_turn, control
from mental_rental.territory import adjacent, keys, extra, remember
from mental_rental.model import setup
from mental_rental.room_bots import negotiate_key
from mental_rental.territory_trials import trial
from mental_rental.simulation import simulate, replay


def kitchen():
    r = trial("neighbours", "minimum", "P4")
    s = setup(r, 1)
    p, q = s.order[:2]
    room = s.players[p].room
    s.layout = [room, "R05"] + sorted(set(s.layout) - {room, "R05"})
    k = "F11#1"
    for pile in [s.decks["furnishings"], *(v.hand for v in s.players.values())]:
        if k in pile:
            pile.remove(k)
    s.installed[k] = (q, "R05")
    return r, s, p, q


def test_key_payment():
    r, s, p, q = kitchen()
    a = Action("Work")
    (key,) = keys(r, s, p, a)
    assert key.nearby and key.reward == 2 and key.fee == 1
    receipt = {}
    args = (r, s, receipt, "sale", p, (a, Action("End")))
    for bad, signature in [(key, p), (replace(key, reward=3), q)]:
        with pytest.raises(ValueError):
            submit_turn(*args, key=bad, signature=signature)
    assert not receipt and not s.spent_keys
    t = submit_turn(*args, key=key, signature=q)
    assert t.players[q].cash == s.players[q].cash + 1
    assert t.players[p].cash == s.players[p].cash + 8
    assert not keys(r, t, q, a)
    remember(r, t, ())
    assert keys(r, t, q, a)[0].fee == 0
    t.installed["F12#1"] = (p, "R05")
    assert control(r, t, "R05") is None and not keys(r, t, p, a)


def test_memory():
    r, s, p, q = kitchen()
    remember(r, s, (p,))
    for month in (2, 3):
        s.month = month
        key, lines = negotiate_key(r, s, p, Action("Work"))
        assert key is None and "rent bluff" in lines[0]
        remember(r, s, ())
    s.month = 4
    assert negotiate_key(r, s, p, Action("Work"))[0].owner == q


def test_grid_and_decor():
    r, s, p, q = kitchen()
    s.layout = sorted(s.layout)
    assert not adjacent(s, "R01", "R05") and not adjacent(s, "R03", "R04")
    assert adjacent(s, "R05", "R08")
    assert not extra(r, s, "F11#1")
    s.installed.update(
        {
            "F12#1": (p, "R05"),
            "F13#1": (p, "R05"),
            "F24#1": (p, "R06"),
            "F25#1": (q, "R06"),
        }
    )
    assert [extra(r, s, k) for k in s.installed] == [1, 1, 1, 0, 1]
    del s.installed["F25#1"]
    assert extra(r, s, "F24#1") == 1
    del s.installed["F24#1"]
    assert not extra(r, s, "F13#1")


def test_replay(tmp_path):
    r = trial("neighbours", "minimum", "P3")
    path = tmp_path / "game.jsonl"
    g = simulate(1, r, ledger=path)
    assert g.final == replay(path, r).states[-1]
    assert any("rent bluff" in str(t["room_talk"]) for t in g.turns)
    assert any(t["key"] and t["key"]["fee"] for t in g.turns)
    assert any(t["intent"]["mode"] == "challenge" for t in g.turns)
