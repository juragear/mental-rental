"""Independent visit declarations, resource use and staged outcomes for two pair trials."""

from copy import deepcopy
from dataclasses import replace
from itertools import permutations

import pytest

from mental_rental.bedroom_cards import FURNITURE, GOALS
from mental_rental.bedrooms import SEATS, Home, moves, stage, start, validate
from mental_rental.model import Data
from mental_rental.variety_flow import Question

TRIALS = ("pairs", "bonus")
P, Q, KITCHEN = "P2", "P1", "R05"
HERBS, MAKER, TOOLS = "F11#1", "F17#1", "F32#1"
MIRROR, CHALK = "F43#1", "F31#2"


def scene(
    edition: str,
    stock: tuple[str, ...] = ("F18#1", "F16#1", "F19#1"),
    bedroom: tuple[str, ...] = (HERBS, MAKER, TOOLS),
    hand: tuple[str, ...] = (),
    guest: tuple[str, ...] = (),
) -> Home:
    s = Home(
        42,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        turn=1,
        edition=edition,
    )
    s.doors[KITCHEN] = [Q]
    s.rooms[KITCHEN], s.rooms[P], s.rooms[Q] = list(stock), list(bedroom), list(guest)
    s.hands[P] = list(hand)
    for k in (*stock, *bedroom, *guest, *hand):
        (s.deck if k in FURNITURE else s.reserve).remove(k)
    validate(s)
    return s


def action(s: Home, room: str = KITCHEN, install: str = "") -> Data:
    [m] = [
        m
        for m in moves(s)
        if m["room"] == room
        and m["card"] == install
        and m["kind"] == ("Play" if install else "Draw")
        and not m["returns"]
    ]
    return m


def declare(m: Data, *effects: str) -> Data:
    i = next(
        i
        for i, v in enumerate(m["visits"])
        if tuple(pair["effect"] for pair in v.get("pairs", [])) == effects
    )
    return dict(type="turn", index=m["index"], visit=i)


def play(s: Home, body: Data) -> tuple[Home, Data]:
    original = deepcopy((s, body))
    after, row = stage(s, body)
    assert (after, row) == stage(s, body) and (s, body) == original
    validate(after)
    v = row["visit"]
    assert v["flows"] == [f for pair in v["pairs"] for f in pair["flows"]]
    for player, outcome in ((P, v), (Q, v["partner"])):
        cost = row["cost"] if player == P else 0
        assert after.cash[player] == s.cash[player] + outcome["cash"] - cost
        assert after.points[player] == s.points[player] + outcome["vp"]
    return after, v


@pytest.mark.parametrize("edition", TRIALS)
def test_menu_preserves_singles_and_keeps_events_exclusive(edition: str) -> None:
    s = scene(edition, hand=("O04#1",))
    initial = deepcopy(s)
    legacy = replace(s, edition="adaptive")
    singles = action(legacy)["visits"]
    m = action(s)
    # A full Pantry offers Fresh as well as Coffee, so there are two ways to power the Maker.
    assert len(singles) == 5 and all("pairs" not in v for v in singles)
    assert m["visits"][:5] == singles
    masked = replace(s, hands={P: s.hands[P]}, deck=["?"] * len(s.deck), reserve=[])
    assert moves(masked) == moves(s) and s == initial
    orders = []
    for v in m["visits"][5:]:
        pairs = v["pairs"]
        assert all(pair in singles and pair["effect"] in s.rooms[P] for pair in pairs)
        assert (v["item"], v["effect"]) == (pairs[0]["item"], pairs[0]["effect"])
        assert len({pair["item"] for pair in pairs}) == len(pairs)
        orders.append(tuple(pair["effect"] for pair in pairs))
    assert len(orders) == (14 if edition == "pairs" else 11)
    assert orders.count((MAKER, TOOLS)) == orders.count((TOOLS, MAKER)) == 2
    assert {o for o in orders if len(o) == 2} == set(permutations(s.rooms[P], 2))
    triples = {o for o in orders if len(o) == 3}
    assert {o[0] for o in triples} == set(s.rooms[P])
    if edition == "pairs":
        assert triples == set(permutations(s.rooms[P]))
    else:
        assert len(triples) == 3
    assert start(9, edition=edition) == replace(
        start(9, edition="adaptive"), edition=edition
    )
    with pytest.raises(ValueError):
        stage(legacy, declare(m, HERBS, MAKER))
    event = next(i for i, v in enumerate(singles) if v["effect"] == "O04#1")
    body = dict(type="turn", index=m["index"], visit=event, answers=[[P, "3"]])
    after, row = stage(s, body)
    assert after.discard == ["O04#1"] and "pairs" not in row["visit"]
    assert after.points == dict(s.points, P1=1, P2=1)


@pytest.mark.parametrize("edition", TRIALS)
def test_two_coffee_sources_can_power_two_distinct_coffee_effects(edition: str) -> None:
    s = scene(edition, ("F18#1", MAKER), (HERBS, "F11#2"))
    options = action(s)["visits"]
    assert len(options) == 8
    actual = [tuple((p["item"], p["effect"]) for p in v["pairs"]) for v in options[4:]]
    assert set(actual) == {
        tuple(zip(a, b))
        for a in permutations(s.rooms[KITCHEN])
        for b in permutations(s.rooms[P])
    }


@pytest.mark.parametrize("edition", TRIALS)
def test_no_reuse_even_across_symbols_or_opposite_roles(edition: str) -> None:
    # The pans supply Gear and Fun with company. Both options spend the same pans.
    pans = scene(edition, ("F12#1",), ("F13#1", "F22#2"))
    assert [v["symbol"] for v in action(pans)["visits"]] == ["Gear", "Fun"]
    # At home each of three cards can be a source or an effect, never both.
    home = scene(edition, (), ("F01#1", "F07#1", MIRROR))
    m = action(home, P)
    assert len(m["visits"]) == 4 and all("pairs" not in v for v in m["visits"])
    for index in (4, [0, 1], True, -1):
        with pytest.raises(ValueError):
            stage(home, dict(type="turn", index=m["index"], visit=index))


@pytest.mark.parametrize("edition", TRIALS)
def test_three_pairs_after_install_only_pay_for_the_chosen_effects(
    edition: str,
) -> None:
    s = scene(edition, bedroom=(HERBS, MAKER), hand=(TOOLS,))
    assert all(len(v.get("pairs", [])) <= 2 for v in action(s)["visits"])
    body = declare(action(s, install=TOOLS), HERBS, MAKER, TOOLS)
    full = edition == "pairs"
    replies = [[P, "1"], [Q, "cash"], [Q, "yes"]] if full else [[P, "1"]]
    after, v = play(s, dict(body, answers=replies))
    assert after.rooms[P] == [HERBS, MAKER, TOOLS] and not after.hands[P]
    assert [p["printed"] for p in v["pairs"]] == [True, full, full]
    assert [p["cash"] for p in v["pairs"]] == [1, 0, 4 if full else 0]
    assert all(isinstance(p["note"], str) for p in v["pairs"])
    assert (v["vp"], v["cash"], v["draws"], v["bonus"]) == (
        (2, 5, 0, 0) if full else (3, 1, 0, 2)
    )
    assert after.hands[Q] == (s.deck[:1] if full else [])
    assert v["partner"] == dict(
        player=Q, cash=4 if full else 2, vp=int(full), draws=int(full)
    )
    assert [p["vp"] for p in v["pairs"]] == [1, 1, int(not full)]
    if not full:
        with pytest.raises(ValueError):
            stage(s, dict(body, answers=[*replies, [Q, "cash"]]))


def test_pause_and_rejection_roll_back_prior_draw_split_and_guest_choices() -> None:
    s = scene("pairs")
    original = deepcopy(s)
    body = declare(action(s), HERBS, MAKER, TOOLS)
    with pytest.raises(Question) as err:
        stage(s, dict(body, answers=[[P, "1"]]))
    q = err.value
    assert (q.player, q.options, q.cash, q.hand) == (Q, ["cash", "point"], 10, [])
    with pytest.raises(Question) as err:
        stage(s, dict(body, answers=[[P, "1"], [Q, "cash"]]))
    assert err.value.player == Q and err.value.cash == 14
    for suffix in (
        [[P, "cash"]],
        [[Q, "cash"], [P, "yes"]],
        [[Q, "point"], [Q, "maybe"]],
    ):
        with pytest.raises(ValueError) as invalid:
            stage(s, dict(body, answers=[[P, "1"], *suffix]))
        assert not isinstance(invalid.value, Question)
    assert s == original


@pytest.mark.parametrize("edition", TRIALS)
def test_solo_shared_install_adds_a_choice_of_two_sources_but_no_triple(
    edition: str,
) -> None:
    # Alone the new grinder can supply Coffee or Gear alongside the Fresh station.
    neon, tile, grinder = "F33#1", "F13#1", "F12#2"
    s = scene(edition, ("F16#1",), (MIRROR, neon, tile), (grinder,))
    s.doors.clear()
    assert [v["effect"] for v in action(s)["visits"]] == [MIRROR]
    m = action(s, install=grinder)
    assert len(m["visits"]) == 7
    assert {tuple(p["effect"] for p in v["pairs"]) for v in m["visits"][3:]} == {
        (MIRROR, neon),
        (neon, MIRROR),
        (MIRROR, tile),
        (tile, MIRROR),
    }
    before = deepcopy(s)
    after, row = stage(s, declare(m, neon, MIRROR))
    assert s == before and after.rooms[KITCHEN] == ["F16#1", grinder]
    v = row["visit"]
    assert "partner" not in v and v["guest"] == ""
    # Neon leads on Fun. The solo Mirror draws but finds no shared symbols.
    assert (v["cash"], v["vp"], v["draws"]) == (
        (2, 1, 1) if edition == "pairs" else (2, 2, 0)
    )


@pytest.mark.parametrize("edition", TRIALS)
@pytest.mark.parametrize("first,second", [(MIRROR, CHALK), (CHALK, MIRROR)])
def test_order_assigns_last_draw_once_and_preserves_adaptive_mirror(
    edition: str, first: str, second: str
) -> None:
    s = scene(edition, ("F16#1", "F12#1"), (MIRROR, CHALK), guest=("F02#1", "F03#1"))
    s.discard = [k for k in s.deck if k not in ("F41#1", "F31#1")]
    s.deck = ["F41#1", "F31#1"]
    validate(s)
    body = declare(action(s), first, second)
    replies = [[P, "Fun"]] if first == CHALK else []
    after, v = play(s, dict(body, answers=replies))
    assert after.hands[P] == s.deck and not after.deck
    assert [p["draws"] for p in v["pairs"]] == [1, 0] and v["draws"] == 1
    assert [p["printed"] for p in v["pairs"]] == [True, edition == "pairs"]
    assert v["bonus"] == int(edition == "bonus")
    if first == CHALK:
        assert (v["vp"], v["cash"]) == (3 if edition == "pairs" else 2, 2)
    else:
        assert (v["vp"], v["cash"]) == ((2, 2) if edition == "pairs" else (3, 0))
