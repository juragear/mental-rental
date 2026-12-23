from collections import Counter
import pytest
from mental_rental.model import SCENARIO, load_rules, setup, validate_powers
from mental_rental.territory import extra, keys, Action
from mental_rental.engine import submit_turn, resolve, score, legal_actions
from mental_rental.powers import bonuses, draw
from mental_rental.experiments import variant
from mental_rental.simulation import simulate, replay


@pytest.fixture
def r():
    return load_rules(scenario=SCENARIO.with_name("powers.json"))


def move(s, k, p, room=None):
    for zone in [*s.decks.values(), *(v.hand for v in s.players.values())]:
        if k in zone:
            zone.remove(k)
    if room:
        s.installed[k] = (p, room)
    else:
        s.players[p].hand.append(k)


def test_deck(r):
    counts = Counter(c.id for c in r.cards.values() if c.rooms)
    assert Counter(counts.values()) == {2: 25, 1: 20}
    assert all(
        counts[c.id] == (2 if c.category == "Décor" else 1)
        for c in r.cards.values()
        if c.rooms
    )
    assert len({str(c.effect) for c in r.cards.values() if c.rooms}) == 45
    r.scenario["powers"]["utility"]["F06"]["op"] = "missing"
    with pytest.raises(ValueError):
        validate_powers(r.scenario, r.rooms)


def test_pairs(r):
    s = setup(r, 7)
    p = s.order[0]
    for i in (1, 2):
        move(s, f"F03#{i}", p, s.players[p].room)
        assert score(r, s, p) == (2 if i == 1 else 6)


@pytest.mark.parametrize(
    "code,room,others",
    [
        ("01", "04", ""),
        ("02", "04", ""),
        ("03", "01", "03:01"),
        ("04", "02", ""),
        ("05", "01", "11:05 21:06"),
        ("11", "05", "41:08"),
        ("12", "05", "11:05"),
        ("13", "05", "21:06"),
        ("14", "05", "11:05:1"),
        ("15", "05", "21:06"),
        ("21", "06", "22:06:1 23:06:2"),
        ("22", "06", ""),
        ("23", "06", "29:06"),
        ("24", "06", "21:06:1"),
        ("25", "06", "24:06"),
        ("31", "09", "21:06"),
        ("32", "09", "17:05"),
        ("33", "09", "41:08:1"),
        ("34", "09", "11:05 21:06"),
        ("35", "09", "15:05"),
        ("41", "07", ""),
        ("42", "08", "41:07"),
        ("43", "08", "11:05"),
        ("44", "07", ""),
        ("45", "08", "21:06 31:09"),
    ],
)
def test_styles(r, code, room, others):
    s = setup(r, 6)
    s.layout = sorted(r.rooms)
    p = s.order[0]
    s.players[p].room = "R" + (room if room < "05" else "03")
    if code == "02":
        s.players[p].banked.append("O04#1")
    k = f"F{code}#1"
    s.installed[k] = (p, "R" + room)
    for token in others.split():
        item, place, *owner = token.split(":")
        s.installed[f"F{item}#{2 if item == code else 1}"] = (
            s.order[int(owner[0])] if owner else p,
            "R" + place,
        )
    assert extra(r, s, k) == 1


@pytest.mark.parametrize(
    "item,kind,card,mode,amount,deck",
    [
        ("09", "Work", "", "", 1, ""),
        ("10", "Play", "01", "", 1, ""),
        ("16", "Play", "11", "", 0, "furnishings"),
        ("19", "Draw", "", "opportunities", 1, ""),
        ("20", "Event", "04", "", 2, ""),
        ("27", "Event", "04", "", 1, ""),
        ("28", "Play", "11", "", 0, "opportunities"),
        ("29", "Play", "06", "", 0, "furnishings"),
        ("30", "Event", "04", "", 0, "furnishings"),
        ("36", "Play", "15", "", 2, ""),
        ("39", "Play", "21", "challenge", 1, ""),
        ("47", "Play", "21", "", 1, ""),
        ("48", "Draw", "", "furnishings", 1, ""),
        ("50", "Work", "", "", 2, ""),
    ],
)
def test_triggers(r, item, kind, card, mode, amount, deck):
    s = setup(r, 6)
    p = s.order[0]
    k = "F" + item + "#1"
    move(s, k, p, r.cards[k].rooms[0])
    if item == "50":
        s.round = 2
        s.players[p].cash = 1
    assert bonuses(r, s, p, kind, "F" + card + "#1", mode, item == "20") == {
        r.cards[k].effect["op"]: (amount, deck)
    }


@pytest.mark.parametrize(
    "op,first,last",
    [
        ("pantry", "F01", "F06"),
        ("storage", "F05", "F01"),
        ("study", "O07", "O04"),
        ("cabinet", "O04", "O07"),
    ],
)
def test_draw(r, op, first, last):
    s = setup(r, 6)
    p = s.order[0]
    if op == "study":
        first, last = [
            next(c.id for c in r.cards.values() if c.goal and (c.vp == 2) == flag)
            for flag in (False, True)
        ]
    d = r.cards[first + "#1"].deck
    s.decks[d] = [first + "#1", last + "#1"]
    draw(r, s, p, d, {op})
    assert s.players[p].hand[-1] == last + "#1"


@pytest.mark.parametrize("room", range(1, 10))
def test_rooms(r, room):
    s = setup(r, 6)
    p = s.order[0]
    tile = f"R{room:02}"
    piece = next(
        k
        for k, c in r.cards.items()
        if tile in c.rooms and c.slots == 1 and c.category == "Décor"
    )
    move(s, piece, p, tile)
    s.players[p].cash = 4 if room == 4 else 10
    a = Action("Work")
    if room in (1, 9):
        move(s, "F23#1", p)
        a = Action("Play", "F23#1", "R06")
    if room == 3:
        s.round = 2
    if room == 6:
        move(s, "O04#1", p)
        a = next(
            x for x in legal_actions(r, s, p) if x.card == "O04#1" and not x.approvals
        )
    if room == 7:
        s.actions[p] = 1
        s.distrust[p] = 3
    if room == 8:
        move(s, "O08#1", p)
        s.players[p].hand.remove("O08#1")
        s.decks["opportunities"].append("O08#1")
        a = Action("Draw", mode="furnishings")
    if room == 3:
        move(s, "O08#1", p)
        s.players[p].hand.remove("O08#1")
        s.decks["opportunities"].append("O08#1")
    base = resolve(r, s, p, a)
    (key,) = keys(r, s, p, a)
    t = submit_turn(r, s, {}, "tx", p, (a, Action("End")), key=key, signature=p)
    assert t.spent_keys == [tile]
    assert (
        t.players[p].cash - base.players[p].cash
        == {1: 2, 4: 2, 5: 1}.get(room, 0) + key.nearby
    )
    if room in (2, 3, 8, 9):
        assert len(t.players[p].hand) == len(base.players[p].hand) + 1
    if room == 5:
        assert t.players[s.order[1]].cash == 7
    if room == 6:
        assert t.actions[p] == 1
    if room == 7:
        assert p not in t.distrust


def test_playback(tmp_path, r):
    path = tmp_path / "powers.jsonl"
    game = variant(r, "minimum", "P3")
    run = simulate(6, game, ledger=path)
    assert replay(path, game).states[-1] == run.final
    assert {x["key"]["room"] for x in run.turns if x["key"]} == set(r.rooms)
