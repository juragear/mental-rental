import ast
import json
from pathlib import Path
from dataclasses import replace
from copy import deepcopy
import pytest
from mental_rental.model import RULES, SCENARIO, Streams, load_rules, read, setup
from mental_rental.engine import (
    Action,
    submit_turn,
    check,
    control,
    legal_actions,
    resolve,
    settle_month,
    score,
    eligible,
)
from mental_rental.simulation import simulate


@pytest.fixture
def r():
    return load_rules()


@pytest.fixture
def s(r):
    return setup(r, 42)


def relocate(s, k, owner, room=None):
    for pile in [*s.decks.values(), *(v.hand for v in s.players.values())]:
        if k in pile:
            pile.remove(k)
    if room:
        s.installed[k] = (owner, room)
    else:
        s.players[owner].hand.append(k)


def test_initial_household(r, s):
    check(r, s)
    assert s.active == "P2"
    assert sorted(v.rent for v in s.players.values()) == [4, 6, 6, 8]
    assert all(v.cash == 6 and len(v.hand) == 4 for v in s.players.values())
    assert [len(v) for v in s.decks.values()] == [21, 0]
    assert len(r.excluded) == 63


def test_ruleset_loader(tmp_path, r):
    path = tmp_path / "rules.json"
    raw = read(RULES)
    path.write_text(json.dumps(raw))
    assert load_rules(path).hash == r.hash
    raw["furnishings"][0]["copies"] = 2
    path.write_text(json.dumps(raw))
    modified = load_rules(path)
    assert "F01#2" in modified.cards and modified.hash != r.hash
    raw["config"]["work_wage"] = 3.5
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError):
        load_rules(path)
    bad = read(SCENARIO)
    bad["furnishings"].append("F07")
    path.write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="Unsupported"):
        load_rules(scenario=path)


def test_random_streams():
    rng = Streams(42)
    assert rng.pick("starter", 4) == 1
    saved = deepcopy(rng)
    rng.pick("other", 5)
    assert rng.pick("starter", 52) == saved.pick("starter", 52)


def test_atomic_transition_work_wage(r, s):
    p = s.active
    before = s.hash()
    legal_actions(r, s, p)
    with pytest.raises(ValueError):
        resolve(r, s, p, Action("End"))
    with pytest.raises(ValueError):
        resolve(r, s, s.order[1], Action("Work"))
    after = resolve(r, s, p, Action("Work"))
    assert after.players[p].cash == 13 and s.hash() == before
    with pytest.raises(ValueError):
        resolve(r, after, p, Action("Work"))


def test_transaction_retries(r, s):
    commits = {}
    before = s.hash()
    p = s.active
    actions = (Action("Work"), Action("End"))
    with pytest.raises(ValueError):
        submit_turn(r, s, commits, "first", p, (Action("Work"), *actions))
    assert not commits and before == s.hash()
    result = submit_turn(r, s, commits, "first", p, actions)
    assert submit_turn(r, result, commits, "first", p, actions) == result
    assert len(commits) == 1
    with pytest.raises(ValueError):
        submit_turn(r, result, commits, "first", p, (Action("End"),))


def test_draw_recycle(r, s):
    p = s.active
    draw = Action("Draw", mode="opportunities")
    assert draw not in legal_actions(r, s, p)
    s = resolve(r, s, p, Action("Draw", mode="furnishings"))
    assert len(s.players[p].hand) == 5
    s = setup(r, 42)
    relocate(s, "O08#1", p)
    s.players[p].hand.remove("O08#1")
    s.discards["opportunities"].append("O08#1")
    after = resolve(r, s, p, draw)
    assert after.players[p].hand[-1] == "O08#1"


def test_single_install_voluntary_reclaim(r, s):
    p = s.active
    relocate(s, "F14#1", p)
    after = resolve(r, s, p, Action("Play", "F14#1", "R05"))
    assert control(r, after, "R05") == p and after.players[p].cash == 3
    assert score(r, after, p) == 3
    after = resolve(r, after, p, Action("Reclaim", "F14#1"))
    assert after.used and after.reclaimed and not after.installed
    assert score(r, after, p) == 0


def test_room_replacement(r, s):
    p, q = s.order[:2]
    relocate(s, "F14#1", q, "R05")
    relocate(s, "F12#1", q, "R05")
    relocate(s, "F11#1", p)
    challenge = Action("Play", "F11#1", "R05", returns=("F12#1",), mode="challenge")
    after = resolve(r, s, p, challenge)
    assert after.players[p].cash == 3 and "F12#1" in after.players[q].hand
    assert control(r, after, "R05") == q
    agreed = replace(challenge, mode="agreed", approvals=(q,))
    with pytest.raises(ValueError):
        resolve(r, s, p, agreed)
    assert resolve(r, s, p, agreed, (q,)).players[p].cash == 5


def test_bedroom_consent_and_beds(r, s):
    p, q = s.order[:2]
    relocate(s, "F01#1", p)
    action = Action("Play", "F01#1", s.players[q].room, approvals=(q,))
    with pytest.raises(ValueError):
        resolve(r, s, p, action)
    resolve(r, s, p, action, (q,))
    relocate(s, "F26#1", p, "R06")
    s.players[q].room = "R06"
    assert Action("Reclaim", "F26#1") not in legal_actions(r, s, p)
    relocate(s, "F08#1", p, "R02")
    s.players[q].room = "R02"
    s.players[p].room = "R02"
    check(r, s)
    assert Action("Reclaim", "F08#1") not in legal_actions(r, s, p)


def test_monthly_rent_lease_outcome(r, s):
    s.seat = len(s.order)
    s.round = 2
    after, rows = settle_month(r, s, {})
    assert sum(x["paid"] for x in rows.values()) == 22 and after.strikes == 1
    s.strikes = 2
    s.month = 12
    after, _ = settle_month(r, s, {})
    assert after.status == "evicted" and after.winner is None
    with pytest.raises(ValueError):
        settle_month(r, after, {})
    for v in s.players.values():
        v.cash = v.rent
    after, _ = settle_month(r, s, {})
    assert after.winner == s.order[0] and after.strikes == 2
    s.players[s.order[-1]].cash += 1
    assert settle_month(r, s, {})[0].winner == s.order[-1]


def test_turn_order(r):
    a = simulate(42, r)
    assert a == simulate(42, r)
    assert len(a.turns) == 96 and a.final.status == "survived"
    assert sum(row["paid"] for row in a.settlements) == 288
    for i in range(12):
        ids = a.start.order
        assert [row["player"] for row in a.turns[8 * i : 8 * i + 8]] == (
            ids[i % 4 :] + ids[: i % 4]
        ) * 2
    assert simulate(42, load_rules(wage=1)).final.status == "evicted"


def test_invariants(r, s):
    s.players[s.active].hand.append(s.decks["furnishings"][0])
    with pytest.raises(ValueError, match="instance"):
        check(r, s)


@pytest.mark.parametrize(
    "card", ["O04", "O07", "O08", "O18", "O21", "O36", "O39", "O50"]
)
def test_opportunity_sides(card, r, s):
    p, q, t, _ = s.order
    k = card + "#1"
    relocate(s, k, p)
    relocate(s, "F17#1", p, "R05")
    relocate(s, "F41#1", p, "R07")
    relocate(s, "F42#1", q, "R07")
    relocate(s, "F43#1", p, "R08")
    relocate(s, "F21#1", p, "R06")
    relocate(s, "F06#1", p, s.players[p].room)
    assert eligible(r, s, p, k)
    a = next(a for a in legal_actions(r, s, p) if a.kind == "Event" and a.card == k)
    after = resolve(r, s, p, a)
    if card in ("O18", "O36"):
        assert after.players[q].cash == after.players[t].cash == 8
    if card in ("O21", "O39", "O08"):
        assert after.players[p].cash == 10
    if card in ("O04", "O07", "O50"):
        assert after.active_events == [k]
    for player in after.players.values():
        player.cash = 15
    after.seat = 4
    after.round = 2
    final, rows = settle_month(r, after, {})
    assert rows[p]["income"] == 1 and not final.active_events
    assert k in final.discards["opportunities"]
    for player in s.players.values():
        player.cash = 15
    s.seat = 4
    s.round = 2
    banked, _ = settle_month(r, s, {p: k})
    assert k in banked.players[p].banked and k not in banked.players[p].hand


def test_project_standards():
    for folder in ("src", "tests"):
        for path in Path(folder).rglob("*.py"):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef):
                    assert node.end_lineno - node.lineno + 1 <= 60, node.name
                    calls = [
                        n.func.id
                        for n in ast.walk(node)
                        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    ]
                    assert node.name not in calls
