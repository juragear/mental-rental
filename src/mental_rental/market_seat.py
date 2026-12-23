"""Run the marketplace trial. Each append-only log is one independent table."""

from __future__ import annotations

import fcntl
import json
from pathlib import Path

import sys

from .house_rules import PLAYERS, Table
from .marketplace import initial, stage, PRICE
from .house_seat import compact, numbers
from .plus import DECK, ROOMS

ROOT = Path("outputs/playtests/marketplace")
LOG = ROOT / "moves"


TABLES = range(1, 31)


def code(uid: str) -> str:
    c = DECK[uid]
    return f"{c.day}{c.reward}{PRICE[uid]}"


def room(g: Table, r: str) -> str:
    seats = g.visits.get(r, [])
    terms = g.doors[r].label() if r in g.doors else "ask"
    return r + ("--" if len(seats) == 2 else f"({seats[0]}/{terms})" if seats else ".")


def read(i: int, folder: Path = LOG) -> Table:
    g = initial(i)
    f = folder / f"{i}.jsonl"
    if f.exists():
        for row in f.read_text().splitlines():
            p, line = json.loads(row)
            g = stage(g, p, line)
    return g


def cards(g: Table) -> str:
    beds = [",".join(code(u) for u in g.beds[q]) for q in PLAYERS]
    return (
        " ".join(beds)
        + " "
        + " ".join(room(g, r) for r in "KLGSM")
        + " tops "
        + " ".join(code(g.piles[r][0]) for r in ROOMS)
        + " b="
        + code(g.piles["G"][1])
    )


def view(g: Table, p: int) -> str:
    due = g.due(p)
    if g.offer:
        o = g.offer
        due += f" {o.room or 'trade'} {o.buyer}>{o.seller}/{o.terms.format()}"
    label = f"{due} w{g.week}s{g.strikes} m{g.opener}"
    text = f"{label} v{numbers(g.vp)} ${numbers(g.cash)}"
    if g.phase != "visit":
        text += " p" + numbers(g.promises)
    if g.phase != "pay":
        text += " " + cards(g)
    last = next((e for e in reversed(g.events) if e["kind"] == "rent"), None)
    if last and g.phase != "pay":
        text += " prev" + numbers(last["pledges"]) + ">" + numbers(last["paid"])
    news = [
        compact(e)
        for e in g.events
        if e["week"] == g.week
        and e["kind"] != "rent"
        and (e["chat"] or e["kind"] not in ("promise", "visit"))
    ]
    return text + " " + " | ".join(news[-7:])


def review(g: Table, p: int) -> str:
    if g.result is None:
        raise ValueError("Still playing")
    parts = []
    for e in g.events:
        if e["kind"] == "rent":
            parts.append(f"w{e['week']}=" + numbers(e["paid"]))
        elif (
            e["actor"] == p
            or e.get("host") == p
            or e["kind"] in ("yes", "no", "counter", "ask")
        ):
            s = (
                compact(e)
                if e["kind"] != "visit"
                else f"{e['actor']} {e['room']} {e['chat']}"
            )
            if e["kind"] == "visit":
                s += f" base{e['suns']} star{e['stars'].get(p, 0)} each${e['share']}"
            if e["kind"] != "promise" or e["chat"]:
                parts.append(s)
    return f"winner={g.result} v{numbers(g.vp)} ${numbers(g.cash)} " + " | ".join(parts)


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
    for q in PLAYERS:
        owed = [i for i, g in games.items() if g.due(q) not in ("-", "end")]
        print(q, len(owed), owed[:5])
    for w in (0,):
        arm = [g for g in games.values() if g.rules.wage == w]
        print(
            w,
            "rent",
            sum(e["kind"] == "rent" for g in arm for e in g.events),
            "visits",
            sum(e["kind"] == "visit" for g in arm for e in g.events),
            "finished",
            sum(g.result is not None for g in arm),
            "evicted",
            sum(g.result == 0 for g in arm),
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
    cli(
        sys.argv[1],
        sys.argv[2] if len(sys.argv) > 2 else "",
        sys.stdin.read().splitlines(),
    )
