"""Examples of cooperative denial with no change to legal actions or occupancy."""

from copy import deepcopy
from dataclasses import replace

import pytest

from mental_rental.bedroom_access import History, Profile, best
from mental_rental.bedroom_cards import FURNITURE, GOALS
from mental_rental.bedroom_play import Choice, choices
from mental_rental.bedrooms import SEATS, Home, open_rooms, stage, validate
from mental_rental.room_block import follow_block, propose_block


def scene(target: str = "P3", hand: str = "", coffee: bool = False) -> Home:
    hands = {p: [] for p in SEATS}
    s = Home(0, hands, [], [], edition="communal")
    s.points[target] = 15
    s.rooms["R05"] = ["F17#1"]
    s.rooms[target] = ["F09#1"]
    if hand:
        s.hands[hand].append("O04#1" if coffee else "O07#1")
        s.rooms["R06"] = ["F27#1"]
    used = {k for pile in (*s.hands.values(), *s.rooms.values()) for k in pile}
    s.deck = [k for k in FURNITURE if k not in used]
    s.discard = [k for k in GOALS if k not in used]
    validate(s)
    return s


def move(s: Home, c: Choice) -> Home:
    return stage(s, dict(type="turn", index=c.move["index"], visit=c.visit))[0]


def test_only_real_moves_deny_access_and_no_other_hand_or_deck_is_read():
    s, style, h = scene(), Profile(True, skip_market="P2"), History()
    original = deepcopy(s)
    options = choices(s, True)
    assert best(options).move["room"] == "P1"
    plan = propose_block(s, style, h, options)
    assert plan and s == original and h == History()
    masked = replace(s, seed=999, deck=["?"] * len(s.deck), hands={"P1": [], "P2": []})
    assert propose_block(masked, style, h, choices(masked, True)) == plan
    c, pact = plan
    assert (pact["leader"], pact["partner"], pact["target"]) == ("P1", "P2", "P3")
    t = move(s, c)
    assert t.doors == {"R05": ["P1"]} and "R05" in open_rooms(t, "P3")
    second = follow_block(t, style, h, choices(t, True), pact)
    assert second
    u = move(t, second)
    assert u.active == "P3" and "R05" not in open_rooms(u, "P3")


@pytest.mark.parametrize(
    "style",
    [
        Profile(True, access=False),
        Profile(True, solo="P1"),
        Profile(False, skip_access="P2"),
    ],
)
def test_opt_out_applies_to_both_parties(style):
    s = scene()
    assert propose_block(s, style, History(), choices(s, style.shared)) is None


@pytest.mark.parametrize("player", ["P1", "P2"])
def test_each_player_can_decline_for_a_better_personal_combo(player):
    s = scene(hand=player)
    assert propose_block(s, Profile(True), History(), choices(s, True)) is None


def test_independent_visits_do_not_count_as_agreements():
    s = scene(hand="P2", coffee=True)
    s.deck.remove("F02#1")
    s.rooms["P1"].append("F02#1")
    validate(s)
    assert best(choices(s, True)).move["room"] == "R05"
    assert propose_block(s, Profile(True), History(), choices(s, True)) is None


def test_only_imminent_threats_with_one_visible_scoring_path():
    lounge, private, early = scene(), scene(), scene()
    lounge.rooms["R06"].append("F24#1")
    lounge.deck.remove("F24#1")
    private.rooms["R05"] = ["F18#1"]
    private.deck.remove("F18#1")
    private.rooms["P3"].append("F17#1")
    early.points["P3"] = 13
    for position in (scene(target="P2"), lounge, private, early):
        validate(position)
        assert (
            propose_block(position, Profile(True), History(), choices(position, True))
            is None
        )


def test_joint_offer_requires_exactly_two_unoccupied_places():
    position = scene(target="P4")
    occupied = replace(position, turn=1, doors={"R05": ["P1"]})
    for s in (occupied, replace(position, capacity=1), replace(position, capacity=4)):
        validate(s)
        assert propose_block(s, Profile(True), History(), choices(s, True)) is None


def test_reconsider_if_a_deal_changes_the_partner_budget_or_rent_is_too_close():
    s, style, h = scene(), Profile(False), History()
    s.turn = 4
    result = propose_block(s, style, h, choices(s, False))
    assert result
    c, pact = result
    t = move(s, c)
    t.cash["P2"] = 4
    assert follow_block(t, style, h, choices(t, False), pact) is None
    s.cash["P1"] = 4
    assert propose_block(s, style, h, choices(s, False)) is None


def test_intervening_player_can_take_the_seat_and_old_promises_expire():
    s, style, h = scene(target="P4"), Profile(True, skip_access="P2"), History()
    result = propose_block(s, style, h, choices(s, True))
    assert result
    c, pact = result
    assert pact["partner"] == "P3"
    t = move(s, c)
    assert follow_block(t, style, h, choices(t, True), pact) is None
    u = move(t, next(c for c in choices(t) if c.move["room"] == "R05"))
    assert follow_block(u, style, h, choices(u, True), pact) is None
    later = replace(u, turn=6, doors={"R05": ["P1"]})
    assert follow_block(later, style, h, choices(later, True), pact) is None
