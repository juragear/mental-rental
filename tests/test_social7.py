"""Seven-card trio is a separate edition. Only full lead rewards change."""

from dataclasses import replace

import pytest

from mental_rental.agent_replay import catalogue, episode
from mental_rental.agent_table import fresh
from mental_rental.bedrooms import stage, start
from mental_rental.hand_limit import OWN_TURN, VERSION, limited_stage
from mental_rental.upkeep import with_tracking
from mental_rental.variety_flow import Question
from test_variety_effects import P, Q, position, check_flows

LAMP, BOOKS, BOOTH = "F02#1", "F07#1", "F33#2"


def run(key, answers=(), **kwargs):
    state, body = position(key, **kwargs)
    before = replace(state, edition="social7")
    after, receipt = limited_stage(before, dict(body, answers=list(answers)), OWN_TURN)
    check_flows(before, after, receipt["visit"])
    return after


def test_boundaries_and_replay():
    assert start(44, edition="social7") == replace(
        start(44, edition="icon"), edition="social7"
    )
    original = catalogue("icon")
    revised = catalogue("social7")
    assert {k for k in original if revised[k] != original[k]} == {LAMP, BOOKS, BOOTH}
    assert {
        k: dict(v, text=original[k]["text"]) for k, v in revised.items()
    } == original
    game = fresh(11, "social7")
    assert game["experiment"] == OWN_TURN
    replay = with_tracking(episode(game))
    assert replay["cards"] == revised
    with pytest.raises(ValueError):
        episode(dict(fresh(11, "social7"), experiment=VERSION))
    del game["experiment"]
    with pytest.raises(ValueError):
        episode(game)
    assert "experiment" not in fresh(11, "icon")


def test_bookshelf_both_must_agree():
    a, b = "F03#1", "F04#1"
    opts = dict(hand=(a,), theirs=(b,))
    result = run(BOOKS, [(P, a), (Q, b), (P, "yes")], **opts)
    assert result.points[P] == result.points[Q] == 2
    assert a in result.hands[Q] and b in result.hands[P]
    for replies in ([(P, "pass")], [(P, a), (Q, "pass")], [(P, a), (Q, b), (P, "no")]):
        failed = run(BOOKS, replies, **opts)
        assert a in failed.hands[P] and b in failed.hands[Q]
        assert sum(failed.points.values()) == 0
    assert sum(run(BOOKS, company=False).points.values()) == 0
    with pytest.raises(ValueError):
        run(BOOKS, [(P, a), (P, b)], **opts)


def test_lamp_sale_or_pass_and_deck_exhaustion():
    with pytest.raises(Question) as pending:
        run(LAMP, [(P, "F41#1")])
    assert pending.value.player == Q
    for response in ("yes", "no"):
        after = run(LAMP, [(P, "F41#1"), (Q, response)])
        assert after.points[P] == 1 and after.points[Q] == 0
        assert (
            after.cash[P] == 8 + (response == "yes") and sum(after.cash.values()) == 32
        )
        assert "F33#1" in (after.hands[Q] if response == "yes" else after.discard)
    assert run(LAMP, company=False, deck=()).points[P] == 1
    assert "F41#1" in run(LAMP, deck=("F41#1",)).hands[P]
    assert "F33#1" in run(LAMP, [(P, "F41#1")], wallet=0).discard


def test_photo_automatic_and_old_edition_unchanged():
    for company, guest, score in (
        (True, ("F03#1",), 1),
        (True, ("F01#1",), 0),
        (False, ("F03#1",), 0),
    ):
        after = run(BOOTH, guest=guest, company=company)
        assert after.cash[P] == 11 and after.cash[Q] == 8
        assert after.points[P] == after.points[Q] == score
    with pytest.raises(ValueError):
        run(BOOTH, [(P, "yes")], guest=("F03#1",))
    old, body = position(BOOTH, guest=("F03#1",))
    prior, _ = stage(replace(old, edition="icon"), dict(body, answers=[(P, "yes")]))
    assert prior.cash[P] == 8 and prior.points[P] == prior.points[Q] == 1
