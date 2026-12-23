"""Local, cooperative CLI for four trusted agents. Only the engine resolves play."""

import fcntl
import json
import os
import re
import secrets
import sys
import time
from dataclasses import asdict
from pathlib import Path

from .bedroom_cards import (
    VISIT_EDITIONS,
    AGENT_EDITIONS,
    get_card,
    reward,
    social_effect,
)
from .bedrooms import COMMON, SEATS, Home, moves, start
from .hand_limit import OWN_TURN, resolve
from .model import Data
from .variety_print import SOCIAL7_EDITIONS, VARIETY_EDITIONS
from .room_rent import propose_even_total
from .seat_menu import detail, panel, resolve_play
from .variety_flow import Question
from .housemates import VERSION as HOUSEMATES, pledges

ROOT = Path("outputs/cards/open/communal/company/agents")
VERSION = "agent-table-1"
ROOMS = dict(zip(COMMON, ("Kitchen", "Lounge", "Bath", "Laundry", "Garage")))


def fresh(seed: int, edition: str = "company", *, players: int = 4) -> Data:
    if edition not in AGENT_EDITIONS:
        raise ValueError("Expected one of " + ", ".join(AGENT_EDITIONS))
    s = start(seed, edition=edition, players=players)
    return dict(
        version=VERSION,
        **({"experiment": OWN_TURN} if edition in SOCIAL7_EDITIONS else {}),
        **({"profiles": HOUSEMATES} if edition in VARIETY_EDITIONS else {}),
        state=asdict(s),
        log=[],
        moves=[],
        offers={},
        sealed={},
        seen={},
    )


def gain(values: tuple[int, ...]) -> str:
    return "".join(f"{n}{c}" for n, c in zip(values, "v$d") if n) or "-"


def card(k: str, edition: str = "company") -> str:
    if edition in VARIETY_EDITIONS:
        return detail(k, edition)
    c = get_card(k, edition)
    where = ",".join(ROOMS.get(t, t) for t in c.places)
    desc = f"{k} {c.name} "
    if c.slots:
        desc += f"${c.price} {c.slots}s {where} gives {c.supplies} "
    if c.needs:
        desc += f"needs {c.needs} for {gain(reward(c, True, edition))}"
        if c.slots and reward(c, False, edition) != reward(c, True, edition):
            desc += f" (private {gain(reward(c, False, edition))})"
    if b := social_effect(k, edition):
        desc += f" with company +{gain(b.bonus)} guest {gain(b.partner)}"
    return desc.strip()


def _action(m: Data, kind: str, edition: str, removing: str) -> str:
    room: str = m["room"]
    visit = ROOMS.get(room, room)
    label = f"{kind} {m['card']} {visit}"
    target = m.get("install", room)
    if kind == "Play" and edition in VISIT_EDITIONS:
        place = ROOMS.get(target, f"{target} bedroom")
        label = f"Play {m['card']} in {place} for ${m['cost']}"
        if discount := get_card(m["card"], edition).price - m["cost"]:
            label += f" (${discount} off)"
        removing = "returning" if target in SEATS else "discarding"
    if m["returns"]:
        label += f" {removing} " + ",".join(m["returns"])
    if target != room:
        label += f" while visiting {visit}"
    return label.strip()


def options(s: Home) -> list[str]:
    lines = []
    for m in moves(s):
        label = f"{m['index']} " + _action(m, m["kind"], s.edition, "remove")
        for i, v in enumerate(m["visits"]):
            label += f" | {m['index']}.{i} {v['effect']} {payout(v)}"
        lines.append(label.strip())
    return lines


def payout(v: Data) -> str:
    if "pairs" in v and "vp" not in v:
        return " + ".join(f"{x['item']}→{x['effect']}" for x in v["pairs"])
    if "text" in v and "vp" not in v:
        return f"via {v['item']} {v['text']}"
    result = gain((v["vp"], v["cash"], v["draws"]))
    if other := v.get("partner"):
        result += f" +{other['player']} " + gain(
            (other["vp"], other["cash"], other["draws"])
        )
    return "no payout" if "text" in v and not result else result


def proposal(s: Home) -> dict[str, int]:
    return propose_even_total(list(s.order), s.cash, s.rent, [])


def view(d: Data, p: str) -> str:
    s = Home(**d["state"])
    if s.edition in VARIETY_EDITIONS:
        return panel(d, p, verbose=True)
    lines = d["log"][d["seen"].get(p, 0) :]
    lines.append(
        f"{s.edition} M{s.month} T{s.turn} {s.active or s.status} rent ${s.rent} strikes {s.strikes} deck {len(s.deck)}"
    )
    for q in s.seats + COMMON:
        here = " ".join(k + ":" + get_card(k, s.edition).supplies for k in s.rooms[q])
        label = f"{q} ${s.cash[q]} {s.points[q]}vp" if q in SEATS else ROOMS[q]
        lines.append(f"{label} [{here}] {' '.join(s.doors.get(q, []))}")
    if s.status != "running":
        return "\n".join(lines + [f"END {s.winner or 'eviction'}"])
    lines.extend("Installed " + card(k, s.edition) for k in s.rooms[p])
    lines.extend(card(k, s.edition) for k in s.hands[p])
    for k, a in d["offers"].items():
        lines.append(
            f"Offer {k} from {a['seller']} for ${a['amount']} " + card(k, s.edition)
        )
    if s.active == p:
        lines.extend(options(s))
    if not s.active:
        lines.append(
            f"Equal proposal {proposal(s)}. Bid sealed."
            if p in d["sealed"]
            else f"BID NOW. Equal proposal {proposal(s)}"
        )
    return "\n".join(lines)


def describe(row: Data, edition: str = "company") -> str:
    if row["type"] == "rent":
        return f"Rent ${row['rent']}. Bids {row['bids']}. Paid {row['paid']}. Short ${row['short']}."
    if row["type"] == "deal":
        return f"{row['buyer']} bought {row['item']} from {row['seller']} for ${row['amount']}."
    text = f"{row['player']} " + _action(row, row["action"], edition, "removing")
    if (v := row["visit"]) and "pairs" in v:
        for pair in v["pairs"]:
            gain_text = payout(pair) if pair["printed"] else "1v bonus"
            if "support" in pair:
                gain_text = (
                    gain((pair["vp"], pair["cash"], pair["draws"])) or "nothing"
                ) + " support"
            text += (
                f" using {pair['effect']} for {gain_text} via {pair['item']} "
                f"({pair['symbol']}). {pair['note']}"
            ).rstrip()
    elif v:
        text += f" using {v['effect']} for {payout(v)}"
        if edition in VARIETY_EDITIONS:
            text += f" via {v['item']} ({v['symbol']}). {v['note']}".rstrip()
    return text


def apply(d: Data, s: Home, body: Data) -> str:
    after, row = resolve(s, body, d.get("experiment", ""))
    d["state"] = asdict(after)
    d["moves"].append(body)
    for k, a in list(d["offers"].items()):
        if k not in after.hands[a["seller"]] or body["type"] == "rent":
            del d["offers"][k]
    return describe(row, s.edition)


def submit(d: Data, s: Home, p: str, n: int) -> str:
    if p not in s.seats or s.active or p in d["sealed"] or not 0 <= n <= s.cash[p]:
        raise ValueError("Wait for rent and bid once within cash")
    bids = d["sealed"].copy()
    bids[p] = n
    if len(bids) < len(s.seats):
        d["sealed"] = bids
        return ""
    report = apply(
        d,
        s,
        dict(type="rent", promises=proposal(s), bids={q: bids[q] for q in s.seats}),
    )
    if s.edition in VARIETY_EDITIONS:
        d.setdefault("rent_history", []).append(
            dict(month=s.month, pledges=pledges(d["log"], s.month), bids=bids)
        )
    d["sealed"] = {}
    return report


def record_line(d: Data, s: Home, line: str) -> None:
    d["log"].append(f"{s.stamp} {line}")
    if "timer" in d:
        d["timer"]["steps"].append(time.monotonic_ns() - d["timer"]["start"])


def play_or_answer(d: Data, s: Home, p: str, body: Data, msg: str) -> str:
    """Only commit after the last decision. Earlier replies remain bound to the move."""
    try:
        report = apply(d, s, body)
    except Question as q:
        d["pending"] = dict(body=body, **vars(q))
        return f"{p} · {msg}" if msg else ""
    if d.pop("pending", None) and msg:
        record_line(d, s, f"{p} · {msg}")
        return report
    return report + (f" · {msg}" if msg else "")


def respond(d: Data, s: Home, p: str, args: list[str]) -> str:
    pending = d["pending"]
    if p != pending["player"] or len(args) < 2 or args[0] != "answer":
        raise ValueError("Waiting for the named player to answer the card")
    old = pending["body"]
    if pending.get("trim"):
        body = dict(
            old, drops=[*old.get("drops", []), *[[p, k] for k in args[1].split(",")]]
        )
    else:
        body = dict(old, answers=[*old.get("answers", []), [p, args[1]]])
    return play_or_answer(d, s, p, body, " ".join(args[2:]))


def command(d: Data, p: str, args: list[str]) -> str:
    s = Home(**d["state"])
    if s.status != "running" or p not in s.seats:
        raise ValueError("No active seat")
    if "pending" in d and args[:1] != ["say"]:
        return respond(d, s, p, args)
    match args:
        case ["say", msg] if msg.strip():
            return f"{p} · {msg}"
        case ["offer", k, n] if k in s.hands[p] and get_card(k).slots and int(n) > 0:
            d["offers"][k] = dict(seller=p, amount=int(n))
            name = get_card(
                k, s.edition if s.edition in VARIETY_EDITIONS else "base"
            ).name
            return f"{p} offers {name} {k} for ${n} to anyone until rent."
        case ["cancel", k] if d["offers"].get(k, {}).get("seller") == p:
            del d["offers"][k]
            return f"{p} withdraws {k}."
        case ["buy", k, n] if (
            k in d["offers"] and d["offers"][k]["amount"] == int(n) and not d["sealed"]
        ):
            body = dict(type="deal", buyer=p, item=k, swap="", **d["offers"][k])
            return play_or_answer(d, s, p, body, "")
        case ["bid", n]:
            return submit(d, s, p, int(n))
        case ["play", number, *msg] if s.active == p:
            i, _, j = number.partition(".")
            body = dict(type="turn", index=int(i), visit=int(j) if j else None)
            return play_or_answer(d, s, p, body, " ".join(msg))
    raise ValueError("Unavailable command or wrong seat")


def ready(d: Data, p: str) -> bool:
    if "pending" in d:
        return bool(d["pending"]["player"] == p)
    s = Home(**d["state"])
    return (
        s.status != "running"
        or s.active == p
        or (not s.active and p not in d["sealed"])
    )


def session(path: Path, p: str, args: list[str]) -> str | None:
    with path.with_suffix(".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if p == "new" and not path.exists():
            if len(args) > 1:
                raise ValueError("Use new [" + "|".join(AGENT_EDITIONS) + "]")
            d = fresh(secrets.randbelow(2**48), args[0] if args else "company")
            answer = "Dealt four private hands."
        else:
            d = json.loads(path.read_text())
            if p not in Home(**d["state"]).seats:
                raise ValueError("Unknown seat at this table")
            if args in (["wait"], ["panel"]) and not ready(d, p):
                return None
            if args in (["wait"], ["show"], ["panel"], ["refresh"]):
                compact = args[0] in ("panel", "refresh")
                if compact and not d["moves"] and p == "P1":
                    d.setdefault("timer", {"start": time.monotonic_ns(), "steps": []})
                answer = panel(d, p) if compact else view(d, p)
                d["seen"][p] = len(d["log"])
            else:
                s = Home(**d["state"])
                if len(args) == 2 and args[0] == "at":
                    args = resolve_play(s, p, args[1])
                line = command(d, p, args)
                if line:
                    record_line(d, s, line)
                answer = line or (
                    "Card decision pending" if "pending" in d else "Bid sealed"
                )
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(d, ensure_ascii=False))
        os.replace(temp, path)
        return answer


def recording(name: str = "live") -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,47}", name):
        raise ValueError("Use a short lowercase recording name without paths")
    return ROOT / (name + ".json")


def main() -> None:
    args = sys.argv[1:]
    name = "live"
    if args[:1] == ["--game"] and len(args) >= 3:
        name, args = args[1], args[2:]
    if not args:
        raise SystemExit("Specify [--game name] new or a seat and command")
    p, *args = args
    ROOT.mkdir(parents=True, exist_ok=True)
    path = recording(name)
    wait = args and args[-1] == "wait"
    try:
        if not wait or len(args) > 1:
            print(session(path, p, args[:-1] if wait else args), flush=True)
        if wait:
            for _ in range(480):
                if (answer := session(path, p, ["wait"])) is not None:
                    print(answer)
                    return
                time.sleep(0.25)
            print("Waiting. Run wait again.")
    except ValueError as exc:
        print("Rejected", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
