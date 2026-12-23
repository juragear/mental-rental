"""Regression positions for the third tabletop trial."""

import sys

import pytest

from mental_rental.__main__ import arguments, main, select_rules
from mental_rental.engine import Action, check, legal_actions, resolve
from mental_rental.model import SCENARIO, read, setup
from mental_rental.powers import draw
from mental_rental.table import furnish, house, table
from mental_rental.territory import control, keys


def move(s, k, p, room=None):
    piles = [*s.decks.values(), *(v.hand for v in s.players.values())]
    next(pile for pile in piles if k in pile).remove(k)
    if room:
        s.installed[k] = p, room
    else:
        s.players[p].hand.append(k)


def test_same_components_and_deal_different_lease():
    old, r = table(haggle=True), house()
    s, before = setup(r, 23), setup(old, 23)
    assert old == table(haggle=True)
    assert s.game_id != before.game_id
    assert s.order == before.order and s.layout == before.layout
    assert s.decks == before.decks and r.cards.keys() == old.cards.keys()
    assert len(r.cards) == 80 and sum(bool(c.goal) for c in r.cards.values()) == 10
    assert r.scenario["household"]["rent"] == 32
    for p in s.order:
        assert s.players[p].hand == before.players[p].hand
        assert s.players[p].cash == 8
    after = resolve(r, s, s.active, Action("Work"))
    assert after.players[s.active].cash == 16


@pytest.mark.parametrize(
    "field,bad",
    [
        ("challenge_key", 1),
        ("secondhand", "yes"),
        ("once", None),
        ("rent_hand", 0),
        ("job_cost", -1),
        ("job_cost", 3),
        ("shared_slots", 1),
    ],
)
def test_invalid_house_options(field, bad):
    cfg = read(SCENARIO.with_name("house.json"))
    with pytest.raises(ValueError):
        furnish({**cfg, field: bad})


@pytest.mark.parametrize(
    "room,group", [("R05", 1), ("R06", 2), ("R07", 4), ("R08", 4), ("R09", 3)]
)
def test_full_room_challenge_returns_only_the_leaders_item(room, group):
    r = house()
    s = setup(r, 42)
    p, leader, other, _ = s.order
    first, second, third, add = [f"F{group}{n}" for n in ("1#1", "1#2", "2#1", "2#2")]
    move(s, add, p)
    move(s, first, leader, room)
    move(s, second, leader, room)
    assert not any(a.mode == "challenge" for a in legal_actions(r, s, p))
    move(s, third, p, room)
    s.spent_keys.append(room)
    check(r, s)
    a = Action("Play", add, room, returns=(first,), mode="challenge")
    choices = [
        x
        for x in legal_actions(r, s, p)
        if x.card == add and x.mode == "challenge" and x.room == room
    ]
    assert a in choices and {x.returns for x in choices} == {(first,), (second,)}
    after = resolve(r, s, p, a)
    assert first in after.players[leader].hand
    assert control(r, after, room) == p and after.spent_keys == [room]
    assert after.players[p].cash == 8 - r.cards[add].price - 2
    check(r, after)
    s.installed[second] = other, room
    assert control(r, s, room) is None
    with pytest.raises(ValueError):
        resolve(r, s, p, a)


@pytest.mark.parametrize(
    "job,room,item",
    [("O08#1", "R09", "F31#1"), ("O21#1", "R05", "F11#1"), ("O39#1", "R08", "F41#1")],
)
def test_contract_spends_the_key_and_pays_guest_without_taking_an_action(
    job, room, item
):
    r = house()
    s = setup(r, 39)
    p, owner, *_ = s.order
    move(s, item, owner, room)
    move(s, job, p)
    a = Action("Event", job)
    k = next(k for k in keys(r, s, p, a) if k.fee == 2)
    with pytest.raises(ValueError):
        resolve(r, s, p, a)
    with pytest.raises(ValueError):
        resolve(r, s, p, a, key=k, signature=p)
    after = resolve(r, s, p, a, key=k, signature=owner)
    assert after.players[p].cash == 22 and after.players[owner].cash == 10
    assert after.spent_keys == [room] and not keys(r, after, p, Action("Work"))
    assert not after.used and after.actions == s.actions
    assert job in after.discards["opportunities"]
    assert Action("Work") in legal_actions(r, after, p)
    check(r, after)


@pytest.mark.parametrize("ops", [set(), {"study"}, {"cabinet"}])
def test_last_opportunity_can_never_pull_from_spent_pile(ops):
    deck = "opportunities"
    action = Action("Draw", mode=deck)
    for r in (house(), table()):
        s = setup(r, 12)
        p = s.active
        while len(s.decks[deck]) > 1:
            s.discards[deck].append(s.decks[deck].pop())
        last = s.decks[deck][0]
        assert action in legal_actions(r, s, p)
        draw(r, s, p, deck, ops)
        check(r, s)
        if r.scenario["table"].get("once"):
            assert s.players[p].hand[-1] == last and not s.decks[deck]
            assert action not in legal_actions(r, s, p)
            with pytest.raises(ValueError):
                resolve(r, s, p, action)
            draw(r, s, p, deck, ops)
            assert len(s.players[p].hand) == 5 and len(s.discards[deck]) == 5
        else:
            assert action in legal_actions(r, s, p)


def test_house_edition_ledger_and_flags(tmp_path, monkeypatch, capsys):
    parser = arguments()
    assert select_rules(parser, parser.parse_args(["--house", "--haggle"])) == house()
    for flag in ("--table", "--balanced", "--combos"):
        with pytest.raises(SystemExit):
            select_rules(parser, parser.parse_args(["--house", flag]))
    path = str(tmp_path / "house.jsonl")
    monkeypatch.setattr(
        sys, "argv", ["mental_rental", "--house", "--seed", "3", "--ledger", path]
    )
    main()
    result = capsys.readouterr().out
    assert "house-table-v3" in result
    monkeypatch.setattr(sys, "argv", ["mental_rental", "--house", "--replay", path])
    main()
    verified = capsys.readouterr().out.splitlines()[0]
    assert "events verified" in verified and verified.split()[-1] in result
