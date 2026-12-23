"""Observer frames must follow the same legal moves and announcements as the CLI."""

from copy import deepcopy
import json

import pytest

from mental_rental.agent_replay import episode
from mental_rental.agent_table import command, fresh
from mental_rental.bedrooms import SEATS
from mental_rental.model import Data


def send(d: Data, seat: str, *args: str) -> None:
    s = d["state"]
    stamp = f"M{s['month']}.{s['turn']}"
    if line := command(d, seat, list(args)):
        d["log"].append(f"{stamp} {line}")


def work_month(d: Data) -> None:
    for _ in range(8):
        s = d["state"]
        p = SEATS[(s["turn"] + s["month"] - 1) % 4]
        send(d, p, "play", "0")


def test_chat_and_turn_with_shared_event_and_guest_cash() -> None:
    d = fresh(13449894671486)
    quote = "Coffee · $2? </script>"
    send(d, "P4", "say", quote)
    send(d, "P1", "play", "10")
    send(d, "P2", "play", "11", "Join me!")
    send(d, "P3", "play", "2.0")
    send(d, "P4", "play", "0")
    original = deepcopy(d)
    result = episode(d)
    assert d == original and result == json.loads(json.dumps(result))
    setup, chat, install, freezer, event, work = result["frames"]
    assert [f["turn"] for f in result["frames"]] == [0, 0, 0, 1, 2, 3]
    assert setup["kind"] == "setup" and chat["state"] == setup["state"]
    assert chat["actor"] == "P4" and chat["text"] == quote
    assert install["kind"] == "turn" and install["text"] == ""
    assert freezer["text"] == "Join me!" and freezer["actor"] == "P2"
    assert freezer["state"]["doors"] == {"P1": ["P1"], "R05": ["P2"]}
    assert event["receipt"]["visit"]["partner"]["cash"] == 2
    assert event["state"]["cash"]["P2"] == freezer["state"]["cash"]["P2"] + 2
    assert event["state"]["points"]["P3"] == 2
    assert event["state"]["discard"] == ["O18#1"]
    assert event["state"]["left"] == 52
    assert event["state"]["doors"]["R05"] == ["P2", "P3"]
    assert work["state"]["doors"] == {}
    assert work["state"]["cash"]["P4"] == 16
    assert not {"deck", "reserve", "sealed", "seen"} & setup["state"].keys()
    assert len(result["cards"]) == 75
    assert result["cards"]["O04#1"]["name"] == "Coffee break"
    assert result["cards"]["F34#2"]["bonus"]["cash"] == 2
    assert result["cards"]["F34#2"]["partner"]["cash"] == 2
    assert result["cards"]["F33#1"]["private"]["vp"] == 0


def test_offer_reprice_cancel_sale_and_expiry() -> None:
    d = fresh(7)
    k, other = d["state"]["hands"]["P1"][:2]
    send(d, "P1", "offer", k, "5")
    send(d, "P1", "cancel", k)
    send(d, "P1", "offer", k, "3")
    send(d, "P4", "buy", k, "3")
    send(d, "P1", "offer", other, "1")
    work_month(d)
    for p in SEATS:
        send(d, p, "bid", "5")
    frames = episode(d)["frames"]
    assert [f["kind"] for f in frames[1:5]] == ["offer", "cancel", "offer", "deal"]
    assert frames[1]["offers"][k] == dict(seller="P1", amount=5)
    assert frames[2]["offers"] == {} and frames[3]["offers"][k]["amount"] == 3
    sale = frames[4]
    assert sale["actor"] == "P4" and not sale["offers"]
    assert k in sale["state"]["hands"]["P4"] and sale["state"]["cash"]["P1"] == 11
    assert other in frames[-2]["offers"] and frames[-1]["offers"] == {}
    assert frames[-1]["month"] == 1 and frames[-1]["state"]["active"] == "P2"
    d["log"][2] = d["log"][2].replace("$3", "$4")
    with pytest.raises(ValueError, match="open offer"):
        episode(d)


def test_sealed_bids_leave_public_history_unchanged_until_reveal() -> None:
    d = fresh(102)
    work_month(d)
    before = episode(d)
    for p in SEATS[:3]:
        send(d, p, "bid", "6")
    assert episode(d) == before
    send(d, "P4", "bid", "8")
    frames = episode(d)["frames"]
    assert frames[:-1] == before["frames"]
    bill = frames[-1]
    assert (bill["kind"], bill["actor"], bill["turn"]) == ("rent", "", 8)
    assert bill["receipt"]["paid"]["P4"] == 2
    assert bill["receipt"]["bids"]["P4"] == 8
    d["moves"][-1]["promises"]["P1"] = 0
    with pytest.raises(ValueError, match="proposal"):
        episode(d)


def test_eviction_is_a_terminal_snapshot() -> None:
    d = fresh(23)
    for _ in range(3):
        work_month(d)
        for p in SEATS:
            send(d, p, "bid", "0")
    state = episode(d)["frames"][-1]["state"]
    assert state["status"] == "evicted" and state["strikes"] == 3
    d["log"].append("M3.8 P4 · Is this over?")
    with pytest.raises(ValueError, match="Unexpected log"):
        episode(d)


@pytest.mark.parametrize(
    "changes",
    [
        {"version": "other"},
        {"moves": [dict(type="reset", seed=123)]},
        {"moves": []},
        {"log": []},
        {"log": ["M1.1 P1 Work"]},
        {"log": ["M1.0 P2 Work"]},
        {"log": ["M1.0 P1 Draw"]},
        {"offers": {"F01#1": dict(seller="P2", amount=1)}},
        {"state": fresh(123)["state"]},
    ],
)
def test_divergent_or_unsupported_recording_is_rejected(changes: Data) -> None:
    d = fresh(123)
    send(d, "P1", "play", "0")
    with pytest.raises(ValueError):
        episode({**d, **changes})
