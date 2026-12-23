"""End-to-end tests of private controls, public descriptions and recording validation."""

import json
from pathlib import Path

import pytest

from mental_rental.agent_table import session
from mental_rental.agent_watch import read
from mental_rental.variety_seat import parse, rematch


@pytest.mark.parametrize(
    "edition,score,cash", [("pairs", 1, 4), ("bonus", 2, 0), ("adaptive", 0, 0)]
)
def test_select_pairs_and_replay_their_full_receipt(
    tmp_path: Path, edition: str, score: int, cash: int
) -> None:
    path = tmp_path / "table.json"
    rematch(path, 4, edition)
    for seat, text in enumerate(("H/F22#1", "G/F31#1", "G/F38#1", "W"), 1):
        session(path, f"P{seat}", parse(text))
    hint = "F22#1+F23#2 via @F23#2"
    assert hint not in str(session(path, "P2", ["show"]))
    panel = str(session(path, "P1", ["panel"]))
    initial = path.read_bytes()
    for choices in ("F22#1+F22#1", "F22#1~F38#1+F23#2", "F22#1+", "F22#1+F23#2+O50#1"):
        with pytest.raises(ValueError):
            session(path, "P1", parse("G/@F23#2//" + choices))
        assert path.read_bytes() == initial
    play = parse("5:G/@F23#2//F22#1~F31#1+F23#2 Nice · thanks!")
    if edition == "adaptive":
        assert hint not in panel
        with pytest.raises(ValueError):
            session(path, "P1", play)
        return
    assert hint in panel
    session(path, "P1", play)
    frame = read(path)["frames"][-1]
    assert frame["text"] == "Nice · thanks! [rent $5]"
    v = frame["receipt"]["visit"]
    assert (v["vp"], v["cash"]) == (score, cash)
    assert [pair["effect"] for pair in v["pairs"]] == ["F22#1", "F23#2"]
    assert frame["state"]["points"]["P1"] == score
    tamper = json.loads(path.read_text())
    tamper["log"][-1] = tamper["log"][-1].replace("using F23#2", "using F23#1")
    path.write_text(json.dumps(tamper))
    with pytest.raises(ValueError, match="Public action"):
        read(path)
