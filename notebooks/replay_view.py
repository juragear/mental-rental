"""Local Jupyter display helpers for the verified research ledger."""

import json
from html import escape
from pathlib import Path

from mental_rental.engine import score, control, owned
from mental_rental.ledger import History, INITIAL, RENT, TURN
from mental_rental.model import Data, Rules, State


def household(r: Rules, s: State, before: State) -> list[Data]:
    rows = []
    for p, v in s.players.items():
        rows.append(
            dict(
                player=p,
                room=r.rooms[v.room].name,
                cash=v.cash,
                delta=v.cash - before.players[p].cash,
                rent=v.rent,
                points=score(r, s, p),
                items=[r.cards[k].name for k in owned(s, p)],
                controls=[
                    room.name
                    for key, room in r.rooms.items()
                    if control(r, s, key) == p
                ],
                goals=v.banked,
                hand=[k + " " + r.cards[k].name for k in v.hand],
            )
        )
    return rows


def frames(r: Rules, history: History) -> list[Data]:
    rows = []
    turn = 0
    for event, state in zip(history.events, history.states, strict=True):
        kind = event["type"]
        if kind not in (INITIAL, TURN, RENT):
            continue
        seq = event["sequence"]
        prior = history.states[max(seq - 2, 0)]
        facts = event["payload"].get("facts", {})
        title = "Opening hands"
        detail = "Four housemates receive their bedrooms, money and private cards."
        if kind == TURN:
            turn += 1
            title = " · ".join(
                filter(
                    None,
                    [facts["player"], facts["action"], facts["item"], facts["room"]],
                )
            )
            detail = facts["reason"]
        if kind == RENT:
            title = f"Rent collected   ${sum(x['paid'] for x in facts.values())}"
            detail = " · ".join(
                f"{p} paid ${v['paid']} of ${v['due']} {v['goal']}"
                for p, v in facts.items()
            )
        rows.append(
            dict(
                seq=seq,
                turn=turn,
                month=event["month"],
                round=event["round"],
                actor=event["actor_id"],
                title=title,
                detail=detail,
                kind=kind,
                status=state.status,
                winner=state.winner,
                strikes=state.strikes,
                players=household(r, state, prior),
                hash=event["after_hash"],
            )
        )
    return rows


def viewer(steps: list[Data]) -> str:
    template = Path(__file__).with_name("replay.html").read_text()
    encoded = json.dumps(steps, ensure_ascii=False).replace("<", "\\u003c")
    page = template.replace("__STEPS__", encoded)
    return f'<div><iframe title="Mental Rental replay" sandbox="allow-scripts" style="width:100%;height:520px;border:0" srcdoc="{escape(page)}"></iframe></div>'
