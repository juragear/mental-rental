"""Support icons replace the flat point on secondary furniture only."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.agent_replay import catalogue
from mental_rental.bedroom_cards import FURNITURE, GOALS
from mental_rental.bedrooms import SEATS, Home, moves, stage, start, validate
from mental_rental.model import Data
from mental_rental.variety_flow import Question

P, Q, KITCHEN = "P2", "P1", "R05"
HERBS, MAKER, TOOLS, MIRROR = "F11#1", "F17#1", "F32#1", "F43#1"


def kitchen(fresh: str = MAKER) -> Home:
    s = Home(
        42,
        {p: [] for p in SEATS},
        FURNITURE.copy(),
        GOALS.copy(),
        turn=1,
        edition="icon",
    )
    s.doors[KITCHEN] = [Q]
    s.rooms[KITCHEN] = ["F18#1", "F16#1", "F19#1"]
    s.rooms[P] = [HERBS, fresh, TOOLS]
    s.rooms[Q] = ["F02#1"]  # Guests share Focus with a bedroom containing the mirror.
    for room in s.rooms.values():
        for k in room:
            s.deck.remove(k)
    validate(s)
    return s


def select(s: Home, *effects: str) -> Data:
    [move] = [m for m in moves(s) if m["room"] == KITCHEN and not m["card"]]
    for i, v in enumerate(move["visits"]):
        if tuple(a["effect"] for a in v.get("pairs", [v])) == effects:
            return dict(type="turn", index=move["index"], visit=i)
    raise AssertionError(effects)


def test_only_bedroom_powers_show_support_and_the_deal_stays_fixed() -> None:
    assert start(21, edition="icon") == replace(
        start(21, edition="bonus"), edition="icon"
    )
    old = catalogue("bonus")
    cards = catalogue("icon")
    eligible = {k for k, c in old.items() if c["slots"] and c["needs"]}
    assert {k for k, c in cards.items() if "support" in c} == eligible
    for k in eligible:
        assert cards[k]["support"] in {"1 VP", "Draw 1", "$2", "$3", "$4", "$5"}
    assert all("support" not in c for c in old.values())
    assert {k: c["text"] for k, c in cards.items()} == {
        k: c["text"] for k, c in old.items()
    }


def test_unchanged_menu_and_single_power() -> None:
    icon = kitchen()
    icon.reserve.remove("O04#1")
    icon.hands[P].append("O04#1")
    bonus = replace(icon, edition="bonus")
    assert moves(icon) == moves(bonus)
    assert select(icon, "O04#1")
    assert all(
        p["effect"] != "O04#1"
        for m in moves(icon)
        for v in m["visits"]
        for p in v.get("pairs", [])
    )
    for s in (icon, bonus):
        after, row = stage(s, dict(select(s, MAKER), answers=[[Q, "cash"]]))
        assert after.points[P] == 1 and after.cash[Q] == s.cash[Q] + 4
        assert "pairs" not in row["visit"]


def test_cash_icons_skip_partner_prompts_and_reject_excess_answers() -> None:
    s = kitchen()
    before = deepcopy(s)
    body = select(s, HERBS, MAKER, TOOLS)
    with pytest.raises(Question) as err:
        stage(s, body)
    assert err.value.player == P
    with pytest.raises(ValueError, match="Excess responses"):
        stage(s, dict(body, answers=[[P, "1"], [Q, "cash"]]))
    assert s == before
    chosen = dict(body, answers=[[P, "1"]])
    after, row = stage(s, chosen)
    assert stage(s, chosen) == (after, row) and s == before
    visit = row["visit"]
    a, b, c = visit["pairs"]
    assert a["printed"] and not b["printed"] and not c["printed"]
    assert (b["support"], c["support"]) == ("$4", "$2")
    assert (visit["cash"], visit["vp"], visit["bonus"]) == (7, 1, 0)
    assert visit["partner"] == dict(player=Q, cash=2, vp=0, draws=0)
    assert visit["flows"] == a["flows"] + b["flows"] + c["flows"]
    assert [part["flows"] for part in (b, c)] == [
        [dict(kind="cash", src="bank", dst=P, amount=n, card="")] for n in (4, 2)
    ]
    assert after.cash == dict(s.cash, P1=10, P2=15)
    assert after.hands[Q] == []
    _, old = stage(replace(s, edition="bonus"), chosen)
    v = old["visit"]
    assert (v["cash"], v["vp"], v["bonus"]) == (1, 3, 2)


def test_leading_with_coffee_leaves_just_the_point_from_herbs() -> None:
    s = kitchen()
    body = select(s, MAKER, HERBS)
    with pytest.raises(Question) as err:
        stage(s, body)
    assert err.value.player == Q
    after, row = stage(s, dict(body, answers=[[Q, "cash"]]))
    extra = row["visit"]["pairs"][1]
    assert extra["support"] == "1 VP" and not extra["flows"]
    assert after.cash == dict(s.cash, P1=12)
    assert after.points == dict(s.points, P2=2)


@pytest.mark.parametrize("left", [0, 1, 2])
def test_support_mirror_draws_only_remaining_stock_without_matching_guest(
    left: int,
) -> None:
    s = kitchen(MIRROR)
    s.deck, s.discard = s.deck[:left], s.deck[left:]
    validate(s)
    body = select(s, HERBS, MIRROR)
    after, row = stage(s, dict(body, answers=[[P, "3"]]))
    v = row["visit"]
    extra = v["pairs"][1]
    assert extra["support"] == "Draw 1"
    assert ("No furnishings left" in extra["note"]) == (left < 2)
    assert not extra["printed"] and v["draws"] == extra["draws"] == int(left == 2)
    assert after.points == dict(s.points, P2=1)
    assert not after.deck and after.hands[P] == s.deck
    assert extra["flows"] == [
        dict(kind="card", src="deck", dst=P, amount=1, card=k) for k in s.deck[1:]
    ]
