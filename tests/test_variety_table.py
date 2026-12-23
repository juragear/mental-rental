"""Four private agents, one staged move, voluntary promises and replay evidence."""

import json
from copy import deepcopy

import pytest

from mental_rental.agent_table import fresh, session
from mental_rental.agent_replay import episode
from mental_rental.agent_watch import read, render
from mental_rental.bedrooms import SEATS
from mental_rental.housemates import NAMES, pledges, rent_memory
from mental_rental.variety_seat import parse


@pytest.fixture
def path(tmp_path):
    f = tmp_path / "game.json"
    f.write_text(json.dumps(fresh(349, "variety")))
    return f


def play(path, p, command):
    return session(path, p, parse(command))


@pytest.mark.parametrize("choice", ["yes", "no"])
def test_guest_alone_controls_brunch_and_its_cost(path, choice):
    assert session(path, "P2", ["panel"]) is None
    first = session(path, "P1", ["panel"])
    assert "F14#1" in first and "F11#2" not in first
    play(path, "P1", "K/F14#1 Come and join me.")
    before = read(path)
    play(path, "P2", "K/@F11#2//F11#2 Breakfast for a buck?")
    pending = read(path)
    assert pending["frames"][-1]["state"] == before["frames"][-1]["state"]
    assert pending["frames"][-1]["text"] == "Breakfast for a buck?"
    assert "ANSWER" in session(path, "P1", ["panel"])
    assert "ANSWER" not in session(path, "P2", ["show"])
    assert session(path, "P3", ["panel"]) is None
    for p, text in (("P2", "!yes"), ("P1", "!x"), ("P2", "W"), ("P3", "offer F01#1 1")):
        original = path.read_text()
        with pytest.raises(ValueError):
            play(path, p, text)
        assert path.read_text() == original
    play(path, "P1", "!" + choice + " My call.")
    data = read(path)
    assert data["names"] == NAMES
    assert data["edition"] == "variety-1"
    assert data["cards"]["F11#2"]["name"] == "Brunch cart"
    assert data["cards"]["F14#1"]["when"] == "alone"
    assert data["cards"]["F14#1"]["alt"] == "Focus"
    reply, turn = data["frames"][-2:]
    assert reply["actor"] == "P1" and reply["text"] == "My call."
    assert turn["actor"] == "P2" and turn["state"]["points"]["P2"] == int(
        choice == "yes"
    )
    assert turn["state"]["cash"]["P1"] == 5 - int(choice == "yes")
    assert turn["state"]["cash"]["P2"] == 9 + int(choice == "yes")
    assert len(turn["receipt"]["visit"]["flows"]) == 1 + int(choice == "yes")
    assert render(data).count("</script>") == 2
    raw = json.loads(path.read_text())
    assert len(raw["timer"]["steps"]) == len(data["frames"]) - 1
    assert raw["moves"][-1]["answers"] == [["P1", choice]]
    raw["moves"][-1]["answers"][0][0] = "P2"
    with pytest.raises(ValueError):
        episode(raw)


def test_disputed_bid_is_public_only_after_reveal_and_uses_bid_not_charge(path):
    for p in SEATS:
        play(path, p, "W")
    for p in SEATS:
        play(path, p, "5:W Rent's sorted.")
    before = read(path)
    for p, amount in zip(SEATS, ("8", "4", "5"), strict=False):
        play(path, p, amount)
        assert read(path) == before
    play(path, "P4", "5")
    final = read(path)["frames"][-1]["receipt"]
    assert final["pledges"] == dict.fromkeys(SEATS, 5)
    assert final["paid"]["P4"] == 3 and final["bids"]["P4"] == 5
    assert final["bids"]["P2"] == 4
    history = json.loads(path.read_text())["rent_history"]
    assert rent_memory(history) == "Below pledge (bid) M1 P2 $5→$4"
    assert pledges(["M2.7 P3 · Hi [rent $5]", "M2.7 P3 · Change [rent $6]"], 2) == {
        "P3": 6
    }
    assert pledges(["M1.7 P3 · Hi [rent $5]"], 2) == {}


def test_sale_uses_distinct_copy_name(path):
    play(path, "P1", "offer F33#2 2")
    play(path, "P2", "buy F33#2 2")
    data = read(path)
    assert "Photo booth" in data["frames"][1]["text"]
    assert "F33#2" in data["frames"][2]["state"]["hands"]["P2"]
    raw = deepcopy(json.loads(path.read_text()))
    raw["log"][0] = raw["log"][0].replace("Photo booth", "Neon sign")
    with pytest.raises(ValueError):
        episode(raw)


def test_observer_can_replay_one_more_dollar_without_altering_the_game(path):
    for p in SEATS * 2:
        play(path, p, "W")
    for p in SEATS:
        play(path, p, "4" if p == "P1" else "5")
    raw = path.read_bytes()
    data = read(path)
    assert all(data["briefs"][p].startswith(NAMES[p] + ".") for p in SEATS)
    end = data["frames"][-1]
    bill = end["receipt"]
    assert bill["short"] == 1 and end["state"]["strikes"] == 1
    assert [v["payer"] for v in bill["cover"]] == list(SEATS)
    for v in bill["cover"]:
        p = v["payer"]
        assert v["bid"] == bill["bids"][p] + 1 and not v["winner"]
        expected = end["state"]["cash"].copy()
        expected[p] -= 1
        assert v["cash"] == expected
    assert path.read_bytes() == raw


def test_matched_rematch_keeps_the_original_and_validates_notes_with_chat(tmp_path):
    from mental_rental.variety_seat import rematch

    path = tmp_path / "rematch.json"
    rematch(path, 452)
    with pytest.raises(FileExistsError):
        rematch(path, 500)
    first = read(path)
    old = episode(fresh(452, "variety"))
    assert first["edition"] == "adaptive-1"
    assert first["frames"] == old["frames"] and first["briefs"] == old["briefs"]
    changed = {k for k, c in first["cards"].items() if c != old["cards"][k]}
    assert changed == {"F32#2", "F33#1", "F43#1"}
    for k in changed:
        a, b = first["cards"][k], old["cards"][k]
        assert a == dict(b, text=a["text"])
    play(path, "P1", "L/F01#1")
    assert first["cards"]["F43#1"]["text"] in session(path, "P2", ["panel"])
    play(path, "P2", "L/@F43#1//F43#1 Hi · fancy meeting you here.")
    f = read(path)["frames"][-1]
    assert f["text"] == "Hi · fancy meeting you here."
    assert f["receipt"]["visit"]["note"] == "Shared with P1 · no matches."
    tampered = json.loads(path.read_text())
    tampered["log"][-1] = tampered["log"][-1].replace("no matches", "Focus")
    with pytest.raises(ValueError, match="Public action"):
        episode(tampered)
