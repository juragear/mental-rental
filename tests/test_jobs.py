from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bargaining import observe, search
from mental_rental.engine import Action, eligible, legal_actions, resolve, submit_turn
from mental_rental.jobs import configure, jobs
from mental_rental.model import setup
from mental_rental.planner import plan, project, visible
from mental_rental.room_bots import negotiate_key
from mental_rental.simulation import simulate, replay
from mental_rental.territory import keys, remember


@pytest.fixture
def r():
    return jobs()


def take(s, k):
    for zone in [*s.decks.values(), *(v.hand for v in s.players.values())]:
        if k in zone:
            zone.remove(k)
            return
    raise AssertionError(k)


def table(r, room):
    s = setup(r, 14)
    p, q = s.order[:2]
    k = {"R05": "F11#1", "R06": "F21#1", "R08": "F41#1", "R09": "F31#1"}[room]
    take(s, k)
    s.installed[k] = (q, room)
    return s, p, q


def get_key(r, s, p, a, room, fee):
    return next(k for k in keys(r, s, p, a) if k.room == room and k.fee == fee)


@pytest.mark.parametrize(
    "room,gross,deck",
    [
        ("R05", 9, None),
        ("R06", 5, "opportunities"),
        ("R08", 8, None),
        ("R09", 8, "furnishings"),
    ],
)
def test_shift(r, room, gross, deck):
    s, p, q = table(r, room)
    a = Action("Work")
    if deck == "opportunities":
        k = next(k for k in s.players[q].hand if k.startswith("O"))
        take(s, k)
        s.discards[deck].append(k)
    before = deepcopy(s)
    key = get_key(r, s, p, a, room, 2)
    preview, _ = project(r, visible(s, p), p, a, key)
    t = resolve(r, s, p, a, key=key, signature=q)
    assert t.players[p].cash == preview.players[p].cash == 6 + gross + key.nearby - 2
    assert t.players[q].cash == 8 and t.actions[p] == 1
    assert len(t.players[p].hand) == 4 + bool(deck)
    if deck:
        assert r.cards[t.players[p].hand[-1]].deck == deck
    assert t.spent_keys == [room] and s == before
    assert not any(k.room == room for k in keys(r, t, p, a))
    remember(r, t, ())
    assert not t.spent_keys
    assert resolve(r, s, p, a).players[p].cash == 12


@pytest.mark.parametrize(
    "card,room,gross",
    [("O08#1", "R09", 11), ("O21#1", "R05", 12), ("O39#1", "R08", 13)],
)
def test_job_requires_matching_approved_unspent_key(r, card, room, gross):
    s, p, q = table(r, room)
    take(s, card)
    s.players[p].hand.append(card)
    a = Action("Event", card)
    assert a in legal_actions(r, s, p)
    key = get_key(r, s, p, a, room, 3)
    before = deepcopy(s)
    for invalid, sign in [
        (None, q),
        (key, p),
        (replace(key, fee=4), q),
        (replace(key, room="R06"), q),
    ]:
        with pytest.raises(ValueError):
            submit_turn(
                r, s, {}, "invalid", p, (a, Action("End")), key=invalid, signature=sign
            )
    assert s == before
    t = submit_turn(r, s, {}, "valid", p, (a, Action("End")), key=key, signature=q)
    assert t.players[p].cash == 6 + gross + key.nearby - 3 and t.players[q].cash == 9
    assert t.actions[p] == 1 and t.actions[q] == 2 and t.spent_keys == [room]
    assert (
        card in t.discards["opportunities"]
        and len(t.players[p].hand) == len(s.players[p].hand) - 1
    )
    s.spent_keys.append(room)
    assert a not in legal_actions(r, s, p)
    s.spent_keys.clear()
    s.installed.clear()
    assert a not in legal_actions(r, s, p)


def test_sale_or_keep_goal_and_visibility(r):
    s, p, q = table(r, "R08")
    card = "O39#1"
    take(s, card)
    for k in s.players[p].hand:
        s.decks[r.cards[k].deck].append(k)
    s.players[p].hand = [card]
    terms, _, _ = search(r, observe(r, s, p), 24, [])
    assert terms[0].target == q and terms[0].value == card
    before = plan(r, s, p, legal_actions(r, s, p))
    s.players[q].hand.clear()
    s.decks["furnishings"].reverse()
    assert before == plan(r, s, p, legal_actions(r, s, p))
    for k in ["F11#1", "F21#1", "F31#1"]:
        s.installed[k] = (p, r.cards[k].rooms[0])
    assert eligible(r, s, p, card)
    assert search(r, observe(r, s, p), 24, []) is None


def test_controller_can_counter_or_decline(r):
    s, p, q = table(r, "R05")
    a = Action("Work")
    k, lines = negotiate_key(r, s, p, a)
    assert k.fee == 2 and "countered" in lines[1]
    s.distrust[p] = 2
    assert negotiate_key(r, s, p, a)[0] is None
    s.distrust.clear()
    take(s, "F12#1")
    s.installed["F12#1"] = (p, "R05")
    assert not keys(r, s, p, a)
    s.installed["F11#1"] = (p, "R05")
    assert negotiate_key(r, s, p, a)[0].fee == 0


def test_job_validation(r):
    cfg = deepcopy(r.scenario["jobs"])
    cfg["contracts"]["O39"]["room"] = "R01"
    with pytest.raises(ValueError):
        configure(r, cfg)
    cfg = deepcopy(r.scenario["jobs"])
    cfg["shifts"]["R05"]["draw"] = "tokens"
    with pytest.raises(ValueError):
        configure(r, cfg)


def test_job_ledger(r, tmp_path):
    path = tmp_path / "jobs.jsonl"
    game = simulate(14, r, ledger=path)
    assert replay(path, r).states[-1] == game.final
    assert any(t["action"] == "Event" and t["card"] == "O39#1" for t in game.turns)
    with pytest.raises(ValueError):
        replay(path, jobs(contracts=False))
