"""Agent observer must stay in sync without exposing sealed bids or future draws."""

import json
from pathlib import Path

import pytest

from mental_rental.agent_table import recording, session
from mental_rental.agent_watch import Stream, render
from mental_rental.bedrooms import SEATS


def test_snapshot_liveness_and_embedded_chat(tmp_path: Path) -> None:
    path = tmp_path / "table.json"
    session(path, "new", [])
    stream = Stream(path)
    before = stream.get()
    assert len(before["frames"]) == 1 and before["seed"] is None
    quote = "</script><p>Hi & goodbye!</p>"
    session(path, "P1", ["say", quote])
    data = stream.get()
    html = render(data)
    assert quote not in html and html.count("</script>") == 2
    payload = html.split('id="episode" type="application/json">')[1].split("</script>")[
        0
    ]
    assert data == json.loads(payload)
    assert len(data["frames"]) == 2 and data["frames"][1]["text"] == quote
    assert all(f'id="{card["id"]}"' in html for card in data["cards"].values())
    for p in SEATS * 2:
        session(path, p, ["play", "0"])
    prior = stream.get()
    for p in SEATS[:3]:
        session(path, p, ["bid", "5"])
        assert stream.get() == prior
    session(path, "P4", ["bid", "7"])
    assert stream.get()["frames"][-1]["receipt"]["paid"]["P4"] == 5


def test_named_tables_keep_default_separate() -> None:
    assert recording("table-2").name == "table-2.json"
    assert recording().name == "live.json"
    for invalid in ("../a", "a/b", "~", "file.json", "", "Watch"):
        with pytest.raises(ValueError):
            recording(invalid)
