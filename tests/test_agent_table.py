"""Trusted local LLM table. Check the information actually sent to each seat."""

from copy import deepcopy
import pytest
from mental_rental.agent_table import command, fresh, ready, view, session
from mental_rental.bedrooms import SEATS


def test_private_start_and_legal_choices():
    d = fresh(123)
    before = deepcopy(d)
    for p in SEATS:
        text = view(d, p)
        for q in SEATS:
            for key in d["state"]["hands"][q]:
                assert (key in text) == (q == p)
        assert ("0 Work" in text) == (p == "P1") == ready(d, p)
    assert d == before
    with pytest.raises(ValueError):
        command(d, "P2", ["play", "0"])
    assert d == before


def test_sealed_and_inspection():
    d = fresh(499)
    for p in SEATS * 2:
        command(d, p, ["play", "0", "Saving for rent"])
    for p in SEATS[:3]:
        assert not command(d, p, ["bid", "6"])
        assert not ready(d, p)
        assert "sealed" not in view(d, "P4")
    with pytest.raises(ValueError):
        command(d, "P1", ["bid", "1"])
    assert "Short $0" in command(d, "P4", ["bid", "8"])
    assert d["state"]["cash"] == dict(P1=18, P2=18, P3=18, P4=22)
    assert d["sealed"] == {} and ready(d, "P2")


def test_market_and_chat(tmp_path):
    path = tmp_path / "table.json"
    session(path, "new", [])
    assert session(path, "P2", ["wait"]) is None
    session(path, "P2", ["say", "Any coffee?"])
    assert "Any coffee?" in session(path, "P1", ["wait"])
    d = fresh(123)
    k = d["state"]["hands"]["P1"][0]
    command(d, "P1", ["offer", k, "3"])
    assert k in view(d, "P2")
    with pytest.raises(ValueError):
        command(d, "P2", ["buy", k, "2"])
    command(d, "P2", ["buy", k, "3"])
    assert k in d["state"]["hands"]["P2"] and not d["offers"]
    assert d["state"]["cash"]["P1"] == 11
