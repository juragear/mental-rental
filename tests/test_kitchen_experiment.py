"""The only card edit is to the supply printed on both copies of the sofa."""

from dataclasses import replace

import pytest

from mental_rental.access_run import play, replay
from mental_rental.bedroom_cards import FURNITURE, GOALS, get_card, reward
from mental_rental.bedroom_play import choices
from mental_rental.bedroom_trade import Market
from mental_rental.bedrooms import moves, start


def test_one_design_changes_without_altering_rewards():
    for k in FURNITURE + GOALS:
        c = get_card(k, "communal")
        new = get_card(k, "kitchen")
        assert new == (replace(c, supplies="Fun") if k.startswith("F24#") else c)
        if new.supplies == "Coffee":
            assert set(new.places) <= {"home", "R05"}
        for shared in [True, False]:
            assert reward(c, shared, "communal") == reward(new, shared, "kitchen")
    with pytest.raises(ValueError):
        get_card("F24#1", "other")
    with pytest.raises(ValueError):
        play(1, True, edition="base")


@pytest.mark.parametrize(
    "edition,icon,effect",
    [
        ("communal", "Coffee", "O04#1"),
        ("kitchen", "Fun", "O07#1"),
    ],
)
def test_trade_planner_and_legal_moves_see_the_same_symbol(edition, icon, effect):
    s = start(34, edition=edition)
    s.rooms["R06"] = ["F24#1"]
    s.hands["P1"] = ["O04#1", "O07#1"]
    planned = max(choices(s, True), key=lambda c: c.score)
    assert planned.move["room"] == "R06" and planned.visit is not None
    visits = moves(s)[planned.move["index"]]["visits"]
    assert [v["effect"] for v in visits] == [effect]
    assert Market(s, True).sources == {icon}


def test_openings_match_and_replays_pin_the_card_edition():
    a = replay(1610009, edition="kitchen")
    b = replay(1610009)
    assert a["cards"] == "kitchen-coffee-1" and b["cards"] == "bedroom-cards-2"
    assert a["result"]["opening"] == b["result"]["opening"]
    assert a == replay(1610009, edition="kitchen")
