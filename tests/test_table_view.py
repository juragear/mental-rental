"""Tabletop presentation tests without a browser dependency."""

from copy import deepcopy
import json
from pathlib import Path
import shutil
import subprocess
import sys

from mental_rental.ledger import History
from mental_rental.model import setup
from mental_rental.social import upgrade
from mental_rental.table import flatmates, house, table

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "notebooks"))
from tabletop import bot_history, frames, group_votes, render  # noqa: E402


def test_adaptive_replay_shows_only_completed_bills_and_public_displacements():
    r = flatmates()
    s = setup(r, 23)
    record = {"P2": [1, 0, 1]}
    swap = [2, "P1", "P2", "F11#1", "F11#2"]
    s.memory = {"record": record, "returns": {"R05": swap}, "market": {"private": 1}}
    f = {"kind": "sealed"}
    assert bot_history(r, s, f) == f
    assert bot_history(upgrade(r), s, f) == dict(f, past_bills=record, last_swap=None)
    assert f == {"kind": "sealed"}
    play = {"action": "Play", "room": "R05"}
    assert bot_history(upgrade(r), s, play) == dict(
        play, past_bills=record, last_swap=swap
    )


def test_group_only_unanimous_trade_free_full_rent():
    votes = []
    people = ["P1", "P2", "P3", "P4"]
    for i, p in enumerate(people):
        facts = dict(
            kind="accept" if i else "proposal",
            shares=dict.fromkeys(people, 7),
            signed=people[: i + 1],
            bill=28,
            trades=[],
        )
        votes.append(dict(kind="RENT_TALK", actor=p, month=2, seq=i, facts=facts))
    votes.append(dict(kind="RENT_SETTLED", actor=None, month=2, seq=4, facts={}))
    old = deepcopy(votes)
    result = group_votes(votes)
    assert len(result) == 2 and result[0]["votes"] == [0, 1, 2, 3] and votes == old
    for change in (
        dict(trades=[{"asset": "cash"}]),
        dict(kind="counter"),
        dict(shares={"P1": 1}),
    ):
        modified = deepcopy(votes)
        modified[1]["facts"].update(change)
        assert group_votes(modified) == modified


def test_pool_caption_is_grounded_in_a_confirmed_play():
    steps = [
        dict(kind="TOKEN_TALK", actor=p, facts=dict(helper="P2", card="O36#2"))
        for p in ("P1", "P2")
    ]
    intent = dict(approvals=["P2"], targets=["P2", "P3"], card="O36#2")
    steps.append(dict(kind="ACTION_COMMITTED", actor="P1", facts=dict(intent=intent)))
    assert group_votes(steps)[0]["recipients"] == ["P2", "P3"]
    intent["approvals"] = ["P4"]
    assert "recipients" not in group_votes(steps)[0]


def test_table_deck_is_embedded_with_real_effects():
    html = render(table(), [], 9)
    assert html.count("</script>") == 1
    assert "__ART__" not in html and "__GAME__" not in html
    assert "houseDrawings" in html and '"amount_each": 5' in html
    if shutil.which("node"):
        script = html.split("<script>")[1].split("</script>")[0]
        subprocess.run(["node", "--check"], input=script, text=True, check=True)


def test_replay_carries_house_rules_and_only_flags_pending_rent_cards():
    r = house()
    s = setup(r, 43)
    s.seat, s.round = 4, 2
    s.actions = dict.fromkeys(s.order, 0)
    card = next(k for k in s.players["P2"].hand if r.cards[k].goal)
    s.memory["arrivals"] = [card]
    t = deepcopy(s)
    t.memory.pop("arrivals")
    t.month, t.round, t.seat = 2, 1, 0
    events = [
        dict(
            sequence=i,
            type=kind,
            actor_id=None,
            month=1,
            round=2,
            payload={},
        )
        for i, kind in enumerate(("RENT_TALK", "RENT_SETTLED"), 1)
    ]
    history = History(events, [s, t])
    html = render(r, frames(r, history), 43)
    data = json.loads(html.split("const game=")[1].split(", steps=game.steps")[0])
    assert [step["arrivals"] for step in data["steps"]] == [[card], []]
    assert data["table"] == r.scenario["table"]
    assert (
        data["cards"]["O08#1"]["cost"] == r.scenario["household"]["event_tokens"]["O08"]
    )
    assert data["rooms"]["R07"]["slots"] == r.rooms["R07"].slots
