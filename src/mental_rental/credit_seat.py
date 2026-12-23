"""Run the cash_credit trial. Each append-only log is one independent table."""

from __future__ import annotations

import fcntl
import json
from pathlib import Path

import sys

from .house_rules import PLAYERS, Table
from .cash_credit import initial, stage
from .house_seat import compact, numbers
from .plus import DECK, ROOMS

ROOT = Path("outputs/playtests/cash_credit")
LOG = ROOT / "moves"


TABLES = range(1, 31)


def code(uid: str) -> str:
    return DECK[uid].day


def room(g: Table, r: str) -> str:
    seats = g.visits.get(r, [])
    terms = g.doors[r].label() if r in g.doors else "ask"
    face = code(g.piles[r][0])
    if len(seats) == 2:
        return r + "--"
    return r + ":" + face + (f"({seats[0]}/{terms})" if seats else "")


def phrase(e: dict) -> str:
    if e["kind"] == "visit":
        text = f"{e['actor']}{e['room']}{e['slot']}+{e['suns']}"
        if e["host"]:
            text += f" C{e['credit']}${e['cash_seat']} fee{e['price']}"
        if e["give"]:
            text += f"x{e['give']}{e['take']}"
        return (text + " " + e["chat"]).strip()
    if e.get("credit"):
        return f"C{e['credit']}${e['cash_seat']} " + compact(e)
    return compact(e)


def read(i: int, folder: Path = LOG) -> Table:
    g = initial(i)
    f = folder / f"{i}.jsonl"
    if f.exists():
        for row in f.read_text().splitlines():
            p, line = json.loads(row)
            g = stage(g, p, line)
    return g


def cards(g: Table) -> str:
    beds = ["".join(code(u) for u in g.beds[q]) for q in PLAYERS]
    return " ".join(beds) + " " + " ".join(room(g, r) for r in ROOMS)


def preview(g: Table) -> str:
    """Spell out the live offer from the original two seats' point of view."""
    o = g.offer
    if o is None:
        return ""
    t = o.terms
    b, s = o.buyer, o.seller
    parts = [f"{o.room or 'trade'} {b}>{s}/{t.format()}"]
    if t.give:
        left = code(g.beds[b][t.give - 1])
        right = code(g.beds[s][t.take - 1])
        parts.append(f"P{b}#{t.give} {left} ↔ P{s}#{t.take} {right}")
    if t.price:
        sender, receiver = (b, s) if t.price > 0 else (s, b)
        parts.append(f"P{sender} pays P{receiver} ${abs(t.price)}")
    if o.room:
        c, m = (b, s) if t.guest_reward == "C" else (s, b)
        parts.append(f"P{c} +{g.rules.party_points}VP, P{m} +${g.rules.party_cash}")
        if o.room in g.doors and str(b) in g.doors[o.room].guests:
            parts.append("Declining keeps the posted invitation live")
    return " " + " | ".join(parts)


def view(g: Table, p: int) -> str:
    due = g.due(p) + preview(g)
    label = f"{due} w{g.week}s{g.strikes} m{g.opener}"
    text = f"{label} v{numbers(g.vp)} ${numbers(g.cash)}"
    if g.phase != "visit":
        text += " p" + numbers(g.promises)
    if g.phase != "pay":
        text += " " + cards(g)
    if g.active == p and g.doors and not (g.offer or g.entry):
        text += " [Entering an invited room accepts its posted terms]"
    last = next((e for e in reversed(g.events) if e["kind"] == "rent"), None)
    if last and g.phase != "pay":
        text += " prev" + numbers(last["pledges"]) + ">" + numbers(last["paid"])
    news = [
        phrase(e)
        for e in g.events
        if e["week"] == g.week
        and e["kind"] != "rent"
        and (e["chat"] or e["kind"] not in ("promise", "visit"))
    ]
    return text + " " + " | ".join(news[-7:])


def review(g: Table, p: int) -> str:
    if g.result is None:
        raise ValueError("Still playing")
    notes = [
        phrase(e)
        for e in g.events
        if e["kind"] == "rent"
        or (
            p in (e["actor"], e.get("host"), e.get("seller"), e.get("buyer"))
            and (e["kind"] != "promise" or e["chat"])
        )
    ]
    return f"winner{g.result} v{numbers(g.vp)} ${numbers(g.cash)} " + " | ".join(notes)


def update(p: int, games: dict[int, Table], lines: list[str], folder: Path) -> None:
    for line in lines:
        if not line.strip():
            continue
        n, _, cmd = line.strip().partition(" ")
        try:
            i = int(n)
            new = stage(games[i], p, cmd)
        except (KeyError, ValueError) as err:
            print("Rejected", n, err)
            continue
        with (folder / f"{i}.jsonl").open("a") as f:
            f.write(json.dumps([p, cmd]) + "\n")
        games[i] = new


def status(games: dict[int, Table]) -> None:
    gs = games.values()
    counts = [sum(g.due(p) not in ("-", "end") for g in gs) for p in PLAYERS]
    events = [e for g in gs for e in g.events]
    print(
        "due",
        counts,
        "bills",
        sum(e["kind"] == "rent" for e in events),
        "visits",
        sum(e["kind"] == "visit" for e in events),
        "finished",
        sum(g.result is not None for g in gs),
        "evicted",
        sum(g.result == 0 for g in gs),
    )


def cli(seat: str, mode: str, lines: list[str], folder: Path = LOG) -> None:
    folder.mkdir(exist_ok=True, parents=True)
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        games = {i: read(i, folder) for i in TABLES}
        if seat == "status":
            status(games)
            return
        p = int(seat)
        if p not in PLAYERS:
            raise ValueError("Invalid seat")
        if mode in ("look", "review"):
            for n in lines:
                if n.strip():
                    g = games[int(n)]
                    print(n, review(g, p) if mode == "review" else view(g, p))
            return
        update(p, games, lines, folder)
        due = [i for i, g in games.items() if g.due(p) not in ("-", "end")]
        # All owed tables are available. Show at most 32 per batch.
        for i in due[:32]:
            print(i, view(games[i], p))
        if not due:
            print(
                "FINISHED"
                if all(g.result is not None for g in games.values())
                else "WAIT"
            )


if __name__ == "__main__":
    args = sys.argv[1:]
    folder = LOG
    if args[0] == "--rematch":
        args = args[1:]
        folder = ROOT / "rematch" / "moves"
    cli(
        args[0], args[1] if len(args) > 1 else "", sys.stdin.read().splitlines(), folder
    )
