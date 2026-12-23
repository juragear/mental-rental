"""Each weekly edition uses the Social 7 deck and resolves the whole winning action."""

from dataclasses import replace

import pytest

from mental_rental.agent_replay import catalogue, episode
from mental_rental.agent_table import fresh
from mental_rental.bedrooms import moves, start, stage
from mental_rental.hand_limit import OWN_TURN, VERSION, limited_stage
from mental_rental.housemates import pledges
from mental_rental.score_seat import display
from mental_rental.upkeep import with_tracking
from test_variety_effects import P, Q, position


@pytest.mark.parametrize("edition", ["weeks", "weeks20"])
def test_weekly_table_is_a_separate_edition(edition):
    game = fresh(11, edition)
    assert game["experiment"] == OWN_TURN
    assert display(game, Q, 0).startswith("W1.0 ")
    assert pledges(["W1.4 P1 · I'll cover five [rent $5]"], 1) == {"P1": 5}
    assert start(11, edition=edition) == replace(
        start(11, edition="social7"), edition=edition
    )
    replay = with_tracking(episode(game))
    assert replay["edition"] == f"{edition}-1"
    assert replay["cards"] == catalogue("social7")
    with pytest.raises(ValueError):
        episode(dict(game, experiment=VERSION))
    del game["experiment"]
    with pytest.raises(ValueError):
        episode(game)


@pytest.mark.parametrize(
    "actor,guest,winner", [(14, 8, P), (7, 14, Q), (14, 14, P), (13, 13, "")]
)
def test_photo_booth_can_finish_on_either_players_points(actor, guest, winner):
    s, body = position("F33#2", guest=("F03#1",))
    s.edition = "weeks"
    s.points.update({P: actor, Q: guest})
    end, _ = limited_stage(s, body, OWN_TURN)
    assert end.points[P] == actor + 1 and end.points[Q] == guest + 1
    assert end.cash[P] == 11 and end.winner == winner
    assert end.status == ("survived" if winner else "running")
    if winner:
        assert end.active == "" and not moves(end)
        with pytest.raises(ValueError, match="Game over"):
            stage(end, body)
    assert stage(replace(s, edition="social7"), body)[0].status == "running"


def test_bookshelf_swap_finishes_and_keeps_overshoot():
    a, b = "F03#1", "F04#1"
    s, body = position("F07#1", hand=(a,), theirs=(b,))
    s.edition = "weeks"
    s.points.update({P: 13, Q: 14})
    end, _ = limited_stage(
        s, dict(body, answers=[[P, a], [Q, b], [P, "yes"]]), OWN_TURN
    )
    assert end.points[P] == 15 and end.points[Q] == 16 and end.winner == Q
    assert a in end.hands[Q] and b in end.hands[P]


@pytest.mark.parametrize(
    "week,strikes,bid,status",
    [
        (9, 0, 5, "running"),
        (9, 1, 4, "running"),
        (9, 2, 4, "evicted"),
        (10, 0, 4, "evicted"),
        (10, 2, 5, "survived"),
    ],
)
@pytest.mark.parametrize("edition,score", [("weeks", 13), ("weeks20", 19)])
def test_deadline_and_eviction(week, strikes, bid, status, edition, score):
    s = replace(start(44, edition=edition), month=week, turn=8, strikes=strikes)
    s.points[P] = score
    body = dict(
        type="rent",
        promises=dict.fromkeys(s.seats, 5),
        bids=dict.fromkeys(s.seats, bid),
    )
    end, _ = stage(s, body)
    assert end.status == status and end.winner == (P if status == "survived" else "")
    if status == "running":
        assert end.month == 10 and end.turn == 0
    if week == 10 and score == 13:
        assert stage(replace(s, edition="social7"), body)[0].status == "running"


@pytest.mark.parametrize(
    "actor,guest,winner",
    [(14, 15, ""), (18, 17, ""), (19, 17, P), (18, 19, Q), (19, 19, P)],
)
def test_weekly_twenty_threshold(actor, guest, winner):
    s, body = position("F33#2", guest=("F03#1",))
    s.edition = "weeks20"
    s.points.update({P: actor, Q: guest})
    after, _ = limited_stage(s, body, OWN_TURN)
    assert after.points[P] == actor + 1 and after.points[Q] == guest + 1
    assert after.winner == winner
    assert bool(after.active) == (not winner)
    if winner:
        with pytest.raises(ValueError, match="Game over"):
            stage(after, body)
