"""Personal console for parallel House Rules games. Sealed amounts stay off screen."""

from __future__ import annotations
import fcntl
import json
from pathlib import Path
import sys
from .house_rules import Table, PLAYERS, initial, stage
from .plus import DECK, ROOMS

ROOT = Path("outputs/playtests/house_rules")
LOG = ROOT / "moves"


def read(i: int) -> Table:
    g = initial(i)
    f = LOG / f"{i}.jsonl"
    if f.exists():
        for row in f.read_text().splitlines():
            p, line = json.loads(row)
            g = stage(g, p, line)
    return g


def numbers(d: dict) -> str:
    return ",".join(str(d.get(q, "-")) for q in PLAYERS)


def room(g: Table, r: str) -> str:
    people = g.visits.get(r, [])
    if len(people) == 2:
        return r + "--"
    face = r + ":" + DECK[g.piles[r][0]].code
    if not people:
        return face
    terms = g.doors[r].label() if r in g.doors else "ask"
    return f"{face}({people[0]}/{terms})"


def compact(e: dict) -> str:
    who = str(e["actor"])
    kind = e["kind"]
    if kind == "rent":
        return "paid " + numbers(e["paid"]) + " lead" + str(e["first"])
    if kind == "visit":
        extra = f" +{e['host']}" if e["host"] else ""
        cmd = e["room"] + str(e["slot"]) + extra
        if e["door"]:
            cmd += "/" + e["door"]
    elif kind == "promise":
        cmd = "p" + str(e["amount"])
    elif kind == "door":
        cmd = e["room"] + "/" + e["door"]
    elif kind == "say":
        cmd = ""
    else:
        swap = f"x{e['give']}{e['take']}" if e["give"] else ""
        cmd = f"{kind}{e['room']}{e['buyer']}>{e['seller']}/{e['price']}{swap}"
    return (who + ":" + cmd + " " + e["chat"]).strip()


def view(g: Table, p: int) -> str:
    mode = g.due(p)
    if g.offer:
        o = g.offer
        mode += f" {o.room or 'trade'} {o.buyer}>{o.seller}/{o.terms.format()}"
    rents = [e for e in g.events if e["kind"] == "rent"]
    prev = ""
    if rents:
        last = rents[-1]
        prev = " last" + numbers(last["pledges"]) + " paid" + numbers(last["paid"])
    text = f"{mode} w{g.week}s{g.strikes} lead{g.opener} v{numbers(g.vp)} ${numbers(g.cash)}{prev}"
    if mode != "pay":
        text += " " + " ".join(
            f"{q}=" + ",".join(DECK[u].code for u in g.beds[q]) for q in PLAYERS
        )
        text += " " + " ".join(room(g, r) for r in ROOMS)
    if g.phase != "visit":
        text += " pledge" + numbers(g.promises)
    news = [
        compact(e)
        for e in g.events
        if e["week"] == g.week
        and e["kind"] != "rent"
        and (e["chat"] or e["kind"] != "promise")
    ]
    return text + " " + " ".join(news[-8:])


def recall(g: Table) -> str:
    if g.result is None:
        raise ValueError("Still playing")
    return (
        " | ".join(compact(e) for e in g.events)
        + f" END {g.result} v{numbers(g.vp)} cash{numbers(g.cash)}"
    )


def update(p: int, games: dict[int, Table], lines: list[str]) -> None:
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
        with (LOG / f"{i}.jsonl").open("a") as f:
            f.write(json.dumps([p, cmd]) + "\n")
        games[i] = new


def cli(seat: str, mode: str, lines: list[str]) -> None:
    LOG.mkdir(exist_ok=True, parents=True)
    with (LOG / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        games = {i: read(i) for i in range(1, 31)}
        if seat == "status":
            for q in PLAYERS:
                owed = [i for i, g in games.items() if g.due(q) not in ("-", "end")]
                print(q, len(owed), owed)
            print(
                "weeks",
                sum(g.week for g in games.values()),
                "done",
                sum(g.result is not None for g in games.values()),
            )
            return
        p = int(seat)
        if p not in PLAYERS:
            raise ValueError("Invalid seat")
        if mode == "review":
            for n in lines:
                if n.strip():
                    print(n, recall(games[int(n)]))
            return
        if mode == "look":
            for n in lines:
                if n.strip():
                    print(n, view(games[int(n)], p))
            return
        update(p, games, lines)
        pending = False
        for i, g in games.items():
            if g.due(p) not in ("-", "end"):
                print(i, view(g, p))
                pending = True
        if not pending:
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
