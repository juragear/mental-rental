"""An immediate invitation goes to one guest, who may negotiate before joining."""

import pytest
from mental_rental.plus import stage
from mental_rental.plus_seat import initial, view


def offered():
    return stage(initial("call", 1), 3, "K1/-2@2x21:6 Two?")


def test_pull_last_guest_forward():
    a = offered()
    assert a.due(2) == "invite" and a.due(4) == "-"
    with pytest.raises(ValueError, match="decision"):
        stage(a, 4, "L1:7")
    with pytest.raises(ValueError):
        stage(a, 2, "L1:6")
    b = stage(a, 2, "K0:6 Deal")
    assert b.cash[2] == 16 and b.beds[2][0] == a.beds[3][1]
    assert b.due(4) == "visit"
    c = stage(stage(b, 4, "G0:6"), 1, "S1:7")
    assert all(c.due(i) == "bid" for i in c.order)


def test_counteroffer_bound_on_yes():
    a = offered()
    b = stage(a, 2, "?-3x23 Three please")
    assert "Three please" in view(b, 3)
    assert b.due(3) == "answer" and b.cash == a.cash and b.beds == a.beds
    with pytest.raises(ValueError):
        stage(b, 3, "?-5")
    c = stage(b, 3, "yes Fine")
    assert c.due(2) == "join"
    for cmd in ["pass", "L0:7", "K1:6", "?-2"]:
        with pytest.raises(ValueError):
            stage(c, 2, cmd)
    d = stage(c, 2, "K0:6")
    assert d.beds[2][2] == a.beds[3][1] and d.cash[2] == 17
    assert "Three please" in view(d, 4)
    assert len(d.history[-1]["talk"]) == 2 and not d.talk
    assert not a.talk and not a.counter


@pytest.mark.parametrize("counter", ["?7", "?-15", "?-2x21", "?-2x41", "yes"])
def test_invalid_requests_rejected(counter):
    with pytest.raises(ValueError):
        stage(offered(), 2, counter)


def test_decline_releases_seat_and_preserves_turn():
    a = offered()
    for g in (stage(a, 2, "pass"), stage(stage(a, 2, "?1"), 3, "pass")):
        assert not g.called and not g.counter and g.due(4) == "visit"
        b = stage(g, 4, "K0:3")
        assert b.beds == a.beds and b.history[-1]["price"] == 0
        c = stage(b, 1, "S1:3")
        assert c.due(2) == "visit"


def test_no_counter_in_old_edition_or_while_paying():
    a = stage(initial("matched", 3), 3, "K1/-2@2x21:6")
    assert a.due(4) == "visit" and not a.called
    with pytest.raises(ValueError):
        stage(a, 4, "?-1")
    b = stage(stage(stage(offered(), 2, "K0:6"), 4, "G0:6"), 1, "S0:6")
    with pytest.raises(ValueError):
        stage(b, 2, "?2")
    assert view(stage(b, 1, "1"), 2) == view(b, 2)
