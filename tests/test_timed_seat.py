"""Compact addresses must pick exactly the requested legal move."""

import json
from dataclasses import replace

import pytest

from mental_rental.agent_replay import episode
from mental_rental.agent_table import fresh, session
from mental_rental.bedrooms import start, moves
from mental_rental.seat_menu import resolve_play


def test_panel_visibility_and_step_timestamps(tmp_path):
    path = tmp_path / "timed.json"
    d = fresh(42, "visit")
    path.write_text(json.dumps(d))
    text = session(path, "P1", ["panel"])
    assert text is not None
    assert all(k in text for k in d["state"]["hands"]["P1"])
    assert all(k not in text for k in d["state"]["hands"]["P2"])
    assert session(path, "P3", ["panel"]) is None
    assert session(path, "P1", ["at", "W My rent is covered."])
    saved = json.loads(path.read_text())
    assert len(saved["timer"]["steps"]) == 1
    assert saved["timer"]["steps"][0] > 0
    assert episode(saved)["frames"][-1]["text"] == "My rent is covered."


def test_remote_address_resolution():
    s = start(42, edition="tradein")
    s.hands["P1"] = ["F28#1"]
    s.rooms["P1"] = ["F06#1"]
    s.rooms["R06"] = ["F22#1"]
    address = "L/@F28#1/F06#1/F28#1"
    play = resolve_play(s, "P1", address)
    i, j = map(int, play[1].split("."))
    m = moves(s)[i]
    assert m["install"] == "P1" and m["room"] == "R06" and m["cost"] == 0
    assert m["visits"][j]["effect"] == "F28#1"
    for state, request in [
        (replace(s, edition="links2"), address),
        (replace(s, doors={"R06": ["P2", "P3"]}), address),
        (s, "L/F28#1/F06#1/F28#1"),
        (s, "W///F28#1"),
        (s, "H///F28#1"),
        (s, "Z/F28#1"),
        (s, "H/@"),
        (s, "H/@F28#1"),
    ]:
        with pytest.raises(ValueError):
            resolve_play(state, "P1", request)
