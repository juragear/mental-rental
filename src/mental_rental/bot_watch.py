"""Re-stage a deterministic Company or Links policy run for the tabletop observer."""

import argparse
from pathlib import Path

from .agent_replay import _frame, catalogue
from .agent_watch import render
from .bedroom_cards import EDITIONS, SOCIAL_EDITIONS
from .bedrooms import Home, SEATS, moves, stage, start
from .company_run import replay
from .model import Data


def _turn(s: Home, row: Data) -> Data:
    for move in moves(s):
        if any(move[k] != row[k] for k in ("card", "room", "returns", "cost")):
            continue
        if move.get("install", move["room"]) != row.get("install", row["room"]):
            continue
        if move["kind"] != row["action"]:
            continue
        visit = move["visits"].index(row["visit"]) if row["visit"] else None
        return dict(type="turn", index=move["index"], visit=visit)
    raise ValueError("Cannot match a logged turn")


def _play(s: Home, row: Data) -> tuple[Home, Data]:
    if row.get("event") == "TRADE_COMMITTED":
        keys = ("buyer", "seller", "item", "swap", "amount")
        body = dict(type="deal", **{k: row[k] for k in keys})
        actor = row["buyer"]
    elif "bill" in row:
        bill = row["bill"]
        body = dict(type="rent", promises=bill["promises"], bids=bill["bids"])
        actor = ""
    elif row.get("type") == "turn":
        body, actor = _turn(s, row), s.active
    else:
        raise ValueError("Unknown policy action")
    after, receipt = stage(s, body)
    expected = row.get("bill", row)
    if any(expected[k] != v for k, v in receipt.items() if k != "type"):
        raise ValueError("Receipt mismatch")
    frame = _frame(s, after, {}, receipt["type"], actor, "", receipt)
    if "bill" in row:
        frame["notes"] = row["talk"]
    return after, frame


def _speech(s: Home, line: str) -> Data:
    who, sep, words = line.partition(" · ")
    actor = who.split(" ")[0]
    if not sep or actor not in SEATS:
        return _frame(s, s, {}, "chat", "", line, {})
    audience = who[len(actor) :].strip()
    text = (audience[:1].upper() + audience[1:] + " · " if audience else "") + words
    return _frame(s, s, {}, "chat", actor, text, {})


def _dialogue(rows: list[Data], i: int) -> list[str]:
    """A trade for access is logged before its turn, with the words on the turn."""
    if rows[i].get("event") == "TRADE_COMMITTED" and not rows[i]["talk"]:
        return list(rows[i + 1]["talk"])
    if rows[i].get("access", {}).get("trade") or "bill" in rows[i]:
        return []
    return list(rows[i]["talk"])


def _scene(s: Home, frames: list[Data], rows: list[Data], i: int) -> Home:
    row = rows[i]
    speech = _dialogue(rows, i)
    for line in speech:
        frames.append(_speech(s, line))
    if row.get("event") != "OFFER_REJECTED":
        s, frame = _play(s, row)
        frames.append(frame)
    if row["month"] != frames[-1]["month"]:
        raise ValueError("Out of order policy log")
    if row["state"] != {k: v for k, v in frames[-1]["state"].items() if k != "discard"}:
        raise ValueError("Simulation snapshot mismatch")
    return s


def from_run(run: Data) -> Data:
    rows = run["rows"]
    result = run["result"]
    edition = result["edition"]
    cards = catalogue(edition)
    s = start(run["seed"], edition=edition)
    frames = [_frame(s, s, {}, "setup", "", "", {})]
    if run.get("cards") != EDITIONS[edition] or "version" not in run:
        raise ValueError("Unversioned bot game")
    if frames[0]["state"] != dict(rows[0]["state"], discard=[]):
        raise ValueError("Simulation opening mismatch")
    for i in range(1, len(rows)):
        s = _scene(s, frames, rows, i)
    if s.status == "running" or (s.winner or "-") != result["winner"]:
        raise ValueError("Simulation ending mismatch")
    actions = {(f["month"], f["turn"]): f for f in frames if f["kind"] == "turn"}
    for cut in run.get("cuts", []):
        actions[cut["month"], cut["turn"]]["cut"] = cut
    for d in run["invites"]:
        if d["status"] == "betrayed":
            actions[d["month"], d["due"]]["betrayal"] = d
    return dict(
        seed=s.seed,
        version=run["version"],
        edition=run["cards"],
        bots=True,
        aggressive=run.get("aggressive", []),
        profile=run["profile"],
        frames=frames,
        cards=cards,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=1610761)
    parser.add_argument("--edition", choices=SOCIAL_EDITIONS, default="links2")
    parser.add_argument("--prefer-home", action="store_true")
    tactics = parser.add_mutually_exclusive_group()
    tactics.add_argument("--rivals", action="store_true")
    tactics.add_argument("--seats", help="P1 to P4, A for aggressive, N for normal")
    args = parser.parse_args()
    roles = args.rivals if args.seats is None else args.seats
    run = replay(args.seed, not args.prefer_home, edition=args.edition, rivals=roles)
    data = from_run(run)
    args.output.write_text(render(data), encoding="utf-8")
    print(args.output.resolve(), len(data["frames"]), "steps")


if __name__ == "__main__":
    main()
