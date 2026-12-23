from copy import deepcopy

import pytest

from mental_rental.combos import combos
from mental_rental.engine import Action, legal_actions, resolve, submit_turn
from mental_rental.model import setup


def test_bedroom_play_requires_the_resident_and_commits_atomically():
    r = combos()
    s = setup(r, 1)
    before = deepcopy(s)
    p = s.active
    play = Action("Play", "F04#2", "R01", approvals=("P3",))
    assert s.players["P3"].room == play.room
    assert play in legal_actions(r, s, p)
    actions = (play, Action("End"))
    commits = {}
    for consent in ((), ("P2",), ("P2", "P3")):
        with pytest.raises(ValueError, match="missing consent"):
            submit_turn(r, s, commits, "tx", p, actions, consent)
        assert s == before and commits == {}

    bad_turn = (play, Action("Work"), Action("End"))
    with pytest.raises(ValueError, match="Work"):
        submit_turn(r, s, commits, "tx", p, bad_turn, ("P3",))
    assert s == before and commits == {}

    result = submit_turn(r, s, commits, "tx", p, actions, ("P3",))
    placed = resolve(r, s, p, play, ("P3",))
    assert result == resolve(r, placed, p, Action("End"))
    assert result.installed[play.card] == (p, play.room)
    assert result.actions["P3"] == before.actions["P3"]
    assert commits["tx"].after == result.hash()
    assert s == before
