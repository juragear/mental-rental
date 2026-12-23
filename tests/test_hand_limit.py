"""Exercise the hand-five wrapper through staging, private prompts and verified replay."""

from copy import deepcopy

import pytest

from mental_rental.agent_replay import episode
from mental_rental.agent_table import command, fresh, record_line
from mental_rental.bedrooms import Home, moves, start, stage
from mental_rental.hand_limit import OWN_TURN, VERSION, limited_stage
from mental_rental.model import Data
from mental_rental.score_seat import display, expand
from mental_rental.upkeep import with_tracking
from mental_rental.variety_flow import Question


def play(table: Data, seat: str, *args: str) -> None:
    prior = Home(**table["state"])
    if msg := command(table, seat, list(args)):
        record_line(table, prior, msg)


def test_trim_either_kind_after_draw_and_replay() -> None:
    for where in (0, 3, -1):
        d = dict(fresh(1, "icon"), experiment=VERSION)
        before = deepcopy(d["state"])
        play(d, "P1", "play", "1", "Checking the deck")
        assert d["state"] == before and d["moves"] == []
        assert "DROP 1" in display(d, "P1", 0)
        assert "DROP 1" not in display(d, "P2", 0)
        key = d["pending"]["hand"][where]
        with pytest.raises(ValueError):
            play(d, "P2", "answer", key)
        with pytest.raises(ValueError, match="discard"):
            play(d, "P1", "answer", "fake")
        play(d, "P1", "answer", key)
        assert len(d["state"]["hands"]["P1"]) == 5
        f = with_tracking(episode(d))["frames"][-1]
        assert f["upkeep"]["moves"]["cards"] == 2
        assert f["receipt"]["drops"] == [["P1", key]]
        assert f["state"]["discard"] == [key]
        d["moves"][-1]["drops"] = []
        with pytest.raises(ValueError):
            episode(d)


def test_hand_five_sale_atomic() -> None:
    d = dict(fresh(2, "icon"), experiment=VERSION)
    key = d["state"]["hands"]["P2"][0]
    old = d["state"]["hands"]["P1"][0]
    play(d, "P2", "offer", key, "2")
    play(d, "P1", "offer", old, "3")
    before = deepcopy(d["state"])
    play(d, "P1", "buy", key, "2")
    assert d["state"] == before
    play(d, "P1", "answer", old)
    assert not d["offers"]
    assert d["state"]["cash"]["P2"] == 10
    assert key in d["state"]["hands"]["P1"]
    assert with_tracking(episode(d))["frames"][-1]["upkeep"]["moves"]["cards"] == 2


def test_baseline_and_invalid_experiments() -> None:
    s = start(11, edition="icon")
    action = dict(type="turn", index=1, visit=None)
    original = deepcopy(s)
    assert len(stage(s, action)[0].hands["P1"]) == 6
    with pytest.raises(Question):
        limited_stage(s, action)
    with pytest.raises(ValueError, match="Excess"):
        limited_stage(s, dict(action, index=0, drops=[["P1", s.hands["P1"][0]]]))
    with pytest.raises(ValueError):
        limited_stage(s, dict(action, drops="bad"))
    with pytest.raises(ValueError):
        limited_stage(start(11), action)
    with pytest.raises(ValueError):
        stage(s, dict(action, drops=[]))
    with pytest.raises(ValueError):
        episode(dict(fresh(12, "icon"), experiment="hand6"))
    assert s == original
    assert expand("-o18b,02") == "!O18#2,F02#1"
    assert expand("!10") == "!10"


def test_dance_mat_guest_and_active_player_trim_separately() -> None:
    """A shared reward creates three excess cards, two of them for the actor."""
    d = dict(fresh(99, "icon"), experiment=VERSION)
    state = d["state"]
    state["turn"] = 1
    state["doors"] = {"R05": ["P1"]}
    for piece, room in (("F04#2", "P2"), ("F13#2", "R05"), ("F15#1", "P1")):
        pile = state["hands"]["P4"] if piece == "F04#2" else state["deck"]
        pile.remove(piece)
        state["rooms"][room].append(piece)
    before = deepcopy(state)
    play(d, "P2", "play", "2.0")
    assert "DROP 1" in display(d, "P1", 0)
    play(d, "P1", "answer", "F03#1")
    assert "DROP 2" in display(d, "P2", 0)
    assert "DROP 2" not in display(d, "P1", 0)
    for invalid in ("F21#1,F21#1", "F27#1", "F21#1,F32#1,F14#2"):
        with pytest.raises(ValueError):
            play(d, "P2", "answer", invalid)
    assert d["state"] == before and not d["moves"]
    play(d, "P2", "answer", "F32#1,F21#1")
    assert d["state"]["discard"] == ["F03#1", "F32#1", "F21#1"]
    assert d["state"]["points"]["P2"] == 1
    assert all(len(d["state"]["hands"][p]) == 5 for p in ("P1", "P2"))
    assert len(d["moves"]) == 1


def seven_by_purchase() -> Data:
    """P1 starts at five, buys three and can still install a piece this turn."""
    table = dict(fresh(2, "icon"), experiment=OWN_TURN)
    for p in ("P2", "P3", "P4"):
        key = table["state"]["hands"][p][0]
        play(table, p, "offer", key, "1")
        play(table, "P1", "buy", key, "1")
        assert "pending" not in table
    assert len(table["state"]["hands"]["P1"]) == 8
    return table


def test_seven_install_after_buy_with_no_interruption() -> None:
    table = seven_by_purchase()
    s = Home(**table["state"])
    bought = s.hands["P1"][5:]
    m = next(m for m in moves(s) if m["card"] in bought)
    play(table, "P1", "play", str(m["index"]))
    f = episode(table)["frames"][-1]
    assert f["receipt"]["card"] in bought
    assert "drops" not in f["receipt"] and "pending" not in table
    assert len(f["state"]["hands"]["P1"]) == 7


@pytest.mark.parametrize("move,excess", [("0", 1), ("1", 2)])
def test_seven_stages_work_and_draw_before_cleanup(move: str, excess: int) -> None:
    d = seven_by_purchase()
    before = deepcopy(d["state"])
    play(d, "P1", "play", move)
    assert d["state"] == before
    assert f"DROP {excess}" in display(d, "P1", 0)
    assert "DROP" not in display(d, "P2", 0)
    cards = d["pending"]["hand"][3 : 3 + excess]
    with pytest.raises(ValueError):
        play(d, "P2", "answer", cards[0])
    play(d, "P1", "answer", ",".join(cards))
    row = episode(d)["frames"][-1]["receipt"]
    assert row["drops"] == [["P1", k] for k in cards]
    assert len(d["state"]["hands"]["P1"]) == 7
    d["moves"][-1].pop("drops")
    with pytest.raises(ValueError):
        episode(d)


def test_guest_over_seven_keeps_cards_through_rent() -> None:
    s = start(99, edition="icon")
    s.turn = 7
    s.doors["R05"] = ["P1"]
    for room, piece in (("P4", "F04#2"), ("R05", "F13#2"), ("P1", "F15#1")):
        pile = s.hands["P4"] if piece == "F04#2" else s.deck
        pile.remove(piece)
        s.rooms[room].append(piece)
    s.hands["P1"].extend([s.deck.pop(), s.deck.pop()])
    after, row = limited_stage(s, dict(type="turn", index=2, visit=0), OWN_TURN)
    assert "drops" not in row and len(after.hands["P1"]) == 8
    rent = dict(
        type="rent", bids=dict.fromkeys(s.seats, 5), promises=dict.fromkeys(s.seats, 5)
    )
    paid, _ = limited_stage(after, rent, OWN_TURN)
    assert len(paid.hands["P1"]) == 8 and paid.month == 2
    with pytest.raises(ValueError):
        limited_stage(after, dict(rent, drops=[]), OWN_TURN)
    with pytest.raises(ValueError):
        limited_stage(start(99), dict(type="turn", index=0, visit=None), OWN_TURN)
    with pytest.raises(ValueError):
        limited_stage(
            s,
            dict(
                type="deal",
                seller="P2",
                buyer="P1",
                item=s.hands["P2"][0],
                swap="",
                amount=1,
                drops=[],
            ),
            OWN_TURN,
        )
