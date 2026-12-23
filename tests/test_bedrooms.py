"""Executable examples for the separate Bedrooms tabletop."""

from copy import deepcopy

import pytest

from mental_rental.bedroom_cards import FURNITURE, GOALS, get_card
from mental_rental.bedrooms import (
    COMMON,
    SEATS,
    BedroomTable,
    Home,
    moves,
    replacements,
    space,
    stage,
    start,
    validate,
)
from mental_rental.model import Data


COFFEE = "F17#1"
DESK = "F09#1"
PC = "F06#1"
GOAL = "O04#1"
PANS = "F12#1"
FREEZER = "F20#1"
WORK = dict(type="turn", index=0, visit=None)
SALE = dict(type="deal", seller="P1", buyer="P2", item=COFFEE, swap="", amount=2)


def example(**piles: list[str]) -> Home:
    """Arrange known cards without adding copies. Use hand_P1 for a private hand."""
    s = Home(42, {p: [] for p in SEATS}, FURNITURE.copy(), GOALS.copy())
    for name, keys in piles.items():
        pile = s.hands[name[5:]] if name.startswith("hand_") else s.rooms[name]
        for key in keys:
            source = s.deck if key in FURNITURE else s.reserve
            source.remove(key)
            pile.append(key)
    validate(s)
    return s


def choose(s: Home, **fields: object) -> Data:
    matches = [m for m in moves(s) if fields.items() <= m.items()]
    assert len(matches) == 1, (fields, matches)
    return matches[0]


def play(s: Home, action: Data, effect: str = "") -> tuple[Home, Data]:
    idx = None
    if effect:
        (idx,) = [i for i, v in enumerate(action["visits"]) if v["effect"] == effect]
    return stage(s, dict(type="turn", index=action["index"], visit=idx))


def bill(bid: int = 5) -> Data:
    return dict(
        type="rent", promises=dict.fromkeys(SEATS, 5), bids=dict.fromkeys(SEATS, bid)
    )


def rejected(s: Home, request: Data) -> None:
    old = deepcopy(s)
    with pytest.raises(ValueError):
        stage(s, request)
    assert s == old


def test_seed_and_physical_setup():
    s = start(42)
    assert s == start(42) and s != start(43)
    assert tuple(s.rooms) == SEATS + COMMON
    assert COMMON == ("R05", "R06", "R07", "R08", "R09")
    assert all(space(items) == 3 for items in s.rooms.values())
    assert s.cash == dict.fromkeys(SEATS, 8) and s.rent == 20
    for hand in s.hands.values():
        assert len(hand) == 5
        assert sum(k in GOALS for k in hand) == 2
    assert len(set(FURNITURE)) == 65 and len(set(GOALS)) == 10
    validate(s)
    for bad in (True, -1, 1.2, 2**53, "42"):
        rejected(s, dict(type="reset", seed=bad))


@pytest.mark.parametrize("where", ["P1", "R05"])
def test_coffee_maker_triggers_own_desk_on_install_then_reopens(where):
    s = example(hand_P1=[COFFEE], P1=[DESK], P2=[PC])
    old = deepcopy(s)
    action = choose(s, card=COFFEE, room=where, returns=[])
    t, receipt = play(s, action, DESK)
    assert s == old
    assert receipt["visit"]["item"] == COFFEE
    assert t.rooms[where][-1] == COFFEE and COFFEE not in t.hands["P1"]
    assert (t.cash["P1"], t.points["P1"], t.doors) == (6, 1, {where: ["P1"]})
    assert not any(m["room"] == "P1" for m in moves(t))
    draw = choose(t, kind="Draw", room="R05")
    if where == "P1":
        assert draw["visits"] == []
        t, _ = play(t, draw)
    else:
        t, _ = play(t, draw, PC)
        assert t.doors == {"R05": ["P1", "P2"]}
        assert t.cash["P2"] == 13 and t.points["P1"] == 1
        assert all(m["room"] != "R05" for m in moves(t))
    for _ in range(2):
        t, _ = stage(t, WORK)
    assert not t.doors and (t.turn, t.active) == (4, "P1")
    t, _ = play(t, choose(t, kind="Draw", room=where), DESK)
    assert t.points["P1"] == 2 and t.doors == {where: ["P1"]}
    for _ in range(3):
        t, _ = stage(t, WORK)
    assert not t.doors and not t.active


@pytest.mark.parametrize("capacity", [1, 2, 4])
def test_available_seats_block_both_draw_and_install_even_without_combo(capacity):
    s = example(hand_P3=[FREEZER])
    s.capacity = capacity
    for i in range(4):
        actions = [m for m in moves(s) if m["room"] == "R05"]
        assert bool(actions) == (i < capacity)
        if i < capacity:
            s, _ = play(s, choose(s, kind="Draw", room="R05"))
        else:
            s, _ = stage(s, WORK)
    assert not s.doors and choose(s, kind="Draw", room="R05")
    reset, _ = stage(s, dict(type="reset", seed=10))
    assert reset.capacity == capacity and reset == start(10, capacity)
    for bad in [True, 0, 3, 5]:
        with pytest.raises(ValueError):
            start(42, bad)


def test_secret_goal_is_an_alternative_to_one_bedroom_effect():
    s = example(R05=[COFFEE], P1=[DESK], hand_P1=[GOAL])
    draw = choose(s, kind="Draw", room="R05")
    assert {v["effect"] for v in draw["visits"]} == {GOAL, DESK}
    assert not any(m["card"] == GOAL for m in moves(s))
    t, _ = play(s, draw, GOAL)
    assert t.points["P1"] == 2 and t.discard == [GOAL]
    assert t.hands["P1"] == [s.deck[0]]
    u, _ = play(s, draw, DESK)
    assert u.points["P1"] == 1 and GOAL in u.hands["P1"] and not u.discard
    w, _ = stage(s, WORK)
    assert w.cash["P1"] == 16 and not w.doors and w.points["P1"] == 0
    rejected(s, dict(WORK, visit=0))


def test_visit_uses_any_shared_room_and_only_own_installed_recipes():
    s = example(P1=["F01#1"], P2=[DESK], R05=[COFFEE, PANS], R09=["F36#1"])
    reordered = deepcopy(s)
    reordered.rooms = dict(reversed(reordered.rooms.items()))
    assert moves(reordered) == moves(s)
    for room in ("R05", "R09"):
        draw = choose(s, kind="Draw", room=room)
        assert [(v["room"], v["effect"]) for v in draw["visits"]] == [(room, "F01#1")]
        t, _ = play(s, draw, "F01#1")
        assert t.points["P1"] == 1 and t.doors == {room: ["P1"]}
    wrong = choose(s, kind="Draw", room="R08")
    assert wrong["visits"] == []
    rejected(s, dict(type="turn", index=wrong["index"], visit=0))
    for move in moves(s):
        assert all(visit["room"] == move["room"] for visit in move["visits"])


def test_freezer_removes_only_coffee_and_keeps_previous_points():
    s = example(R05=[PANS, COFFEE], P1=[DESK], hand_P2=[FREEZER])
    s, _ = play(s, choose(s, kind="Draw", room="R05"), DESK)
    assert {m["room"] for m in moves(s) if m["card"] == FREEZER} == {"R05"}
    replace = choose(s, card=FREEZER, returns=[COFFEE])
    assert replace["rent"] == 23
    assert not replace["visits"]
    t, row = play(s, replace)
    assert t.rooms["R05"] == [PANS, FREEZER] and t.rent == 23
    assert row["returns"] == t.discard == [COFFEE]
    assert t.points["P1"] == 1
    assert all(COFFEE not in hand for hand in t.hands.values())
    assert t.doors == {"R05": ["P1", "P2"]}


def test_private_replacement_returns_to_hand_and_never_increases_rent():
    s = example(P1=[DESK, PC], hand_P1=[COFFEE])
    assert s.rent == 20
    action = choose(s, room="P1", card=COFFEE, returns=[PC])
    t, _ = play(s, action, DESK)
    assert t.hands["P1"] == [PC] and not t.discard and t.rent == 20
    assert t.rooms["P1"] == [DESK, COFFEE]
    assert replacements([PANS], COFFEE) == [(), (PANS,)]
    stock = [PANS, COFFEE, "F11#1"]
    assert replacements(stock, FREEZER) == [
        (PANS, COFFEE),
        (PANS, "F11#1"),
        (COFFEE, "F11#1"),
    ]
    assert replacements([COFFEE, "F14#1"], FREEZER) == [("F14#1",)]


def test_only_affordable_legal_locations_and_no_score_for_installing():
    s = example(hand_P1=[FREEZER, DESK, COFFEE], P2=[PC])
    choices = {(m["card"], m["room"]) for m in moves(s) if m["card"]}
    assert choices == {(FREEZER, "R05"), (DESK, "P1"), (COFFEE, "P1"), (COFFEE, "R05")}
    t, _ = play(s, choose(s, card=COFFEE, room="R05"))
    assert t.doors == {"R05": ["P1"]} and sum(t.points.values()) == 0
    s.cash["P1"] = 1
    assert {m["kind"] for m in moves(s)} == {"Work", "Draw"}


def test_draw_takes_last_card_before_bonus_and_empty_deck_still_allows_visits():
    s = example(P1=["F19#1"], R05=["F16#1"])
    s.discard.extend(s.deck[1:])
    del s.deck[1:]
    draw = choose(s, kind="Draw", room="R05")
    assert draw["visits"][0]["draws"] == 0
    t, _ = play(s, draw, "F19#1")
    assert not t.deck and t.hands["P1"] == s.deck
    for _ in range(3):
        t, _ = stage(t, WORK)
    home = choose(t, kind="Home", room="R05")
    t, _ = play(t, home, "F19#1")
    assert t.doors == {"R05": ["P1"]} and t.hands["P1"] == s.deck


def test_moves_are_pure_and_ignore_other_hands_and_hidden_draw_order():
    s = example(P1=[DESK], R05=[COFFEE], hand_P2=[GOAL], hand_P4=[PC])
    old = deepcopy(s)
    before = moves(s)
    assert s == old
    s.hands["P2"], s.hands["P4"] = s.hands["P4"], s.hands["P2"]
    s.deck.reverse()
    assert moves(s) == before
    assert [v["effect"] for v in choose(s, kind="Draw", room="R05")["visits"]] == [DESK]


def test_sale_or_swap_outside_own_turn_even_at_inspection():
    s = example(hand_P1=[COFFEE], hand_P2=[PC])
    s.turn = 2
    t, _ = stage(s, SALE)
    assert t.active == "P3" and t.cash == dict(P1=10, P2=6, P3=8, P4=8)
    assert t.hands["P2"] == [PC, COFFEE] and not t.hands["P1"]
    s.turn = 8
    t, _ = stage(s, dict(SALE, swap=PC, amount=-1))
    assert t.cash == dict(P1=7, P2=9, P3=8, P4=8)
    assert t.hands["P2"] == [COFFEE] and t.hands["P1"] == [PC]
    assert not moves(t) and t.turn == 8


def test_failed_second_leg_and_invalid_terms_never_move_a_card():
    s = example(hand_P1=[COFFEE, GOAL], hand_P2=[PC], P2=[DESK])
    for bad in (
        dict(swap=DESK),
        dict(swap=COFFEE),
        dict(item=GOAL),
        dict(item=DESK),
        dict(amount=9),
        dict(amount=True),
        dict(amount=0),
        dict(amount=-1),
        dict(swap=PC, amount=-9),
        dict(buyer="P1"),
        dict(seller="P9"),
    ):
        rejected(s, dict(SALE, **bad))


def test_clockwise_collection_caps_payment_and_bad_bids_fail_together():
    s = start(42)
    rejected(s, bill())
    s.turn, s.month = 8, 2
    rejected(s, dict(bill(), bids={"P1": 5}))
    rejected(s, dict(bill(), promises=dict.fromkeys(SEATS, 9)))
    rejected(s, dict(bill(), bids=dict.fromkeys(SEATS, False)))
    rejected(s, WORK)
    t, result = stage(s, bill(8))
    assert result["paid"] == dict(P2=8, P3=8, P4=4, P1=0)
    assert sum(t.cash.values()) == 12 and t.strikes == 0
    assert t.active == "P3" and t.month == 3


def test_shortfall_prevents_early_win_and_three_strikes_evict():
    s = start(42)
    s.points["P1"] = 16
    for strikes in range(1, 4):
        s.turn = 8
        s, row = stage(s, bill(0))
        assert row["short"] == 20 and s.strikes == strikes
        assert not s.winner
    assert s.status == "evicted" and not moves(s)
    rejected(s, WORK)
    rejected(s, SALE)
    t, _ = stage(s, dict(type="reset", seed=42))
    assert t == start(42)


def test_paid_target_finishes_and_missed_last_rent_has_priority():
    s = example(P3=[PC])
    s.points.update(P2=16, P3=16)
    s.turn = 8
    t, _ = stage(s, bill())
    assert t.status == "survived" and t.winner == "P3"
    s.cash["P2"] += 1
    t, _ = stage(s, bill())
    assert t.winner == "P2"
    s.month = 12
    t, _ = stage(s, bill(4))
    assert t.status == "evicted" and t.strikes == 1 and not t.winner


def test_full_twelve_months_with_rotating_first_seat_and_a_single_winner():
    s = start(1610000)
    for month in range(12):
        order = SEATS[month % 4 :] + SEATS[: month % 4]
        assert s.month == month + 1 and s.turn == 0
        for p in order * 2:
            assert s.active == p
            s, _ = stage(s, WORK)
        assert not moves(s)
        s, _ = stage(s, bill())
    assert s.status == "survived" and s.winner == "P1"
    assert s.month == 12 and s.cash == dict.fromkeys(SEATS, 8 + 12 * (16 - 5))
    validate(s)


def test_table_isolates_client_data_and_rejects_stale_inputs():
    table = BedroomTable(42)
    old = table.state()
    for request in (
        None,
        WORK,
        dict(WORK, revision=False),
        dict(WORK, revision=0, costs=0),
        dict(WORK, revision=0, index=-1),
        dict(WORK, revision=0, index=True),
        dict(WORK, revision=0, visit=False),
    ):
        with pytest.raises(ValueError):
            table.move(request)
        assert table.state() == old
    result = table.move(dict(WORK, revision=0))
    assert result["revision"] == 1 and result["state"]["cash"]["P1"] == 16
    result["state"]["cash"].clear()
    result["state"]["hands"]["P1"].clear()
    result["moves"].clear()
    assert table.current.cash["P1"] == 16 and len(table.current.hands["P1"]) == 5
    with pytest.raises(ValueError):
        table.move(dict(WORK, revision=0))
    assert table.revision == 1 and table.current.turn == 1
    table.move(dict(type="reset", revision=1, seed=42))
    assert table.state() == dict(old, revision=2)


def test_validator_rejects_wrong_stock_balance_room_and_duplicate_visitor():
    s = example(P1=[DESK], R05=[PANS, FREEZER])
    mistakes = [
        lambda x: x.deck.append(COFFEE),
        lambda x: x.cash.update(P1=-1),
        lambda x: x.doors.update(R05=["P1"], R06=["P1"]),
        lambda x: x.doors.update(R05=["P1", "P2", "P3"]),
        lambda x: x.doors.update(P1=["P2"]),
        lambda x: x.doors.update(R05=["P9"]),
        lambda x: x.rooms["P1"].append(x.rooms["R05"].pop()),
        lambda x: x.rooms["R05"].append(x.deck.pop(x.deck.index(COFFEE))),
    ]
    for corrupt in mistakes:
        bad = deepcopy(s)
        corrupt(bad)
        with pytest.raises(ValueError):
            validate(bad)
    with pytest.raises(ValueError):
        get_card("F17#2")
