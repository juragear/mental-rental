"""A chair can be offered to the table. Each waiting player gets one pitch."""

import pytest
from mental_rental.plus import stage, start
from mental_rental.plus_seat import view


def opening(version="porch-10"):
    return stage(start(254100, version, 1), 1, "L0/2:8 A seat for two dollars.")


@pytest.mark.parametrize("version", ["porch-10", "porch-11"])
def test_competing_prices_and_swaps_are_just_proposals(version):
    g = opening(version)
    assert g.due(2) == "pitch" and g.due(3) == "-"
    with pytest.raises(ValueError):
        stage(g, 3, "?1")
    a = stage(g, 2, "?3x22 I can beat that.")
    assert a.pitches and not g.pitches
    assert "I can beat that." in view(a, 3)
    b = stage(stage(a, 3, "?4 Four."), 4, "pass")
    assert b.due(1) == "pick" and b.cash == g.cash and b.beds == g.beds
    for bad in ("pick4", "pick1", "pick9", "yes", "?1", "pick2x23"):
        with pytest.raises(ValueError):
            stage(b, 1, bad)
    c = stage(b, 1, "pick2 I need that card.")
    assert c.due(2) == "join" and not c.pitches and b.pitches
    for bad in ("K0:8", "L1:8", "pass", "?1"):
        with pytest.raises(ValueError):
            stage(c, 2, bad)
    d = stage(c, 2, "L0:8")
    assert d.cash[2] == 15 and d.cash[1] == 13
    assert d.beds[1][1] == g.beds[2][1] and d.beds[2][1] == g.beds[1][1]
    assert d.due(3) == "visit" and d.vp[1] == 1 + int(version == "porch-11")
    assert d.history[-1]["price"] == 3 and len(d.history[-1]["talk"]) == 4


@pytest.mark.parametrize("response", ["pass", "?1"])
def test_unclaimed_seat_keeps_posted_price(response):
    a = stage(stage(stage(opening(), 2, response), 3, "pass"), 4, "pass")
    if response != "pass":
        a = stage(a, 1, "pass")
    assert not a.called and not a.pitches and a.due(2) == "visit"
    b = stage(a, 2, "L0:8")
    assert b.cash[1] == 8 and b.cash[2] == 12 and b.history[-1]["price"] == 2
    assert not b.talk and len(b.history[-1]["talk"]) >= 3


def test_no_named_chairs_no_financing_and_only_waiting_players():
    a = start(254100, "porch-10", 1)
    with pytest.raises(ValueError):
        stage(a, 1, "K2/0@2:8")
    for bad in ("L0:8", "?7", "?-7", "?-1x32x21", "?0x20"):
        with pytest.raises(ValueError):
            stage(opening(), 2, bad)
    b = stage(a, 1, "S1:8")
    assert b.due(2) == "visit"
    c = stage(b, 2, "K3/0:8")
    d = stage(stage(c, 3, "pass"), 4, "?-1")
    e = stage(stage(d, 2, "pick4"), 4, "K2:8")
    assert e.due(3) == "visit"
    f = stage(e, 3, "G0/1:8")
    assert not f.called and all(f.due(p) == "bid" for p in f.order)
    with pytest.raises(ValueError):
        stage(f, 2, "pick3")


def test_legacy_open_price_still_waits():
    g = opening("porch-9")
    assert g.due(2) == "visit" and not g.called
    with pytest.raises(ValueError):
        stage(g, 2, "?1")
