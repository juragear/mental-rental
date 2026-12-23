"""Private console to play independent tables side by side. Never choose a move."""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import time

from .agent_table import ready, recording, session
from .bedrooms import Home, moves
from .housemates import pledges
from .hand_limit import LIMIT, OWN_LIMIT, OWN_TURN, VERSION as HAND5
from .model import Data
from .seat_menu import ROOMS, detail, _pending
from .variety_print import PRINT
from .variety_seat import parse, rematch

ROOT = Path("outputs/playtests/upkeep/markers")
LETTERS = "abcdefghij"
WEEK_DEALS = {"weeks": "bh", "weeks20": "h"}
CODES = {r: k for k, r in ROOMS.items()}


def short(x: str) -> str:
    return re.sub(
        r"\b([FO])(\d\d)#([12])",
        lambda m: ("o" if m[1] == "O" else "") + m[2] + ("b" if m[3] == "2" else ""),
        x,
    )


def expand(line: str) -> str:
    if line.startswith("-") and re.fullmatch(
        r"-(?:o?\d{2}b?,)*o?\d{2}b?", line.split()[0]
    ):
        return "!" + expand_card(line[1:])
    if line.startswith(("say ", "!")) or line.isdecimal():
        return line
    verb = re.match(r"^(offer |buy |cancel |\d+:)", line)
    head = verb.group() if verb else ""
    addr, sep, chat = line[len(head) :].partition(" ")
    return head + expand_card(addr) + sep + chat


def expand_card(address: str) -> str:
    addr, sep, chat = address.partition(" ")
    changed = re.sub(
        r"(?<!\d)(o?)(\d\d)(b?)",
        lambda m: ("O" if m[1] else "F") + m[2] + ("#2" if m[3] else "#1"),
        addr,
    )
    return changed + sep + chat


def activations(s: Home) -> str:
    out: dict[str, None] = {}
    for m in moves(s):
        if not m["visits"]:
            continue
        name = CODES.get(m["room"], "H")
        item = ("@" if "install" in m else "") + m["card"]
        for v in m["visits"]:
            effect = "+".join(x["effect"] for x in v.get("pairs", [v]))
            if "+" in effect:
                effect = "+".join(sorted(effect.split("+")))
            addr = "/".join([name, item, ",".join(m["returns"]), effect])
            out.setdefault(short(addr), None)
    return " ".join(out)


def recent(d: Data, n: int) -> str:
    notes = []
    for line in d["log"][n:]:
        line = line.split(" ", 1)[1]
        if line.startswith("Rent "):
            a = line.partition("Bids ")[2].partition("}.")[0]
            notes.append("Bids " + ",".join(re.findall(r": (\d+)", a)))
            if d["state"]["edition"] == "initiative":
                paid = dict(
                    re.findall(r"'(P[1-4])': (\d+)", line.partition("Paid ")[2])
                )
                notes.append("Paid " + ",".join(paid[p] for p in sorted(paid)))
        elif " · " in line:
            notes.append(line[:2] + " " + line.partition(" · ")[2])
        elif "bought" in line or "offers" in line:
            notes.append(line)
    return short(" | ".join(notes))


def display(d: Data, p: str, seen: int) -> str:
    s = Home(**d["state"])
    bills = pledges(d["log"], s.month)
    seats = " ".join(
        f"{q[-1]}:{s.cash[q]}$/{s.points[q]}v"
        + ("=" + str(bills[q]) if q in bills else "")
        for q in s.seats
    )
    show = f"{s.stamp} R{s.rent} S{s.strikes} {seats}"
    if s.edition == "initiative":
        show += " First " + s.starter
    if top := s.discard[-1:] if d.get("experiment") else []:
        show += " bin " + short(top[0])
    if chat := recent(d, seen):
        show += " " + chat
    if s.status != "running":
        return show + " END " + (s.winner or "eviction")
    if "pending" in d:
        question = d["pending"]
        if question.get("trim") and question["player"] == p:
            limit = OWN_LIMIT if d["experiment"] == OWN_TURN else LIMIT
            return (
                show
                + " DROP "
                + str(len(question["hand"]) - limit)
                + " from "
                + short(",".join(question["hand"]))
            )
        return show + " " + _pending(d["pending"], p, s.edition)
    if not s.active:
        return show + " BID"
    rooms = []
    for r, ks in s.rooms.items():
        people = "".join(q[-1] for q in s.doors.get(r, []))
        if ks or people:
            rooms.append(CODES.get(r, r) + "[" + ",".join(ks) + "]" + people)
    offers = " ".join(k + "$" + str(o["amount"]) for k, o in d["offers"].items())
    todo = ("PLEDGE " if s.turn >= len(s.seats) else "") + "MOVE"
    return short(
        f"{show}\n{todo} {' '.join(rooms)} hand {','.join(s.hands[p])} sale {offers} | {activations(s)}"
    )


def targets(state: Data, p: str) -> dict[str, int]:
    return {"v": state["points"][p], **({"s": state["strikes"]} if p == "P1" else {})}


def correction(d: Data, p: str, sheet: Data) -> str:
    changes = []
    for key, n in targets(d["state"], p).items():
        if (prior := sheet.get(key, 0)) != n:
            changes.append(f"{key}{prior}+{n - prior}=?")
    return " ".join(changes)


def mark(d: Data, p: str, sheet: Data, line: str) -> str:
    actual = targets(d["state"], p)
    while m := re.match(r"^([vs])(\d+)(?: |$)", line):
        k = m[1]
        if k not in actual:
            raise ValueError("Only P1 moves the dial")
        old = sheet.get(k, 0)
        val = int(m[2])
        sheet.setdefault("moves", []).append(
            dict(frame=len(d["log"]), kind=k, old=old, placed=val, due=actual[k])
        )
        if val != actual[k]:
            raise ValueError("Check " + k + " arithmetic")
        sheet[k] = val
        line = line[m.end() :].strip()
    if correction(d, p, sheet):
        raise ValueError("Set marker first")
    return line


def at_table(name: str, p: str, attempt: str, log: Data) -> str:
    path = recording(name)
    d = json.loads(path.read_text())
    if log.get("done"):
        return ""
    if not ready(d, p):
        return "Wait, command ignored" if attempt else ""
    try:
        if attempt:
            line = mark(d, p, log, attempt)
            for part in line.split("|") if line and line != "end" else []:
                session(path, p, parse(expand(part.strip())))
                if "pending" in json.loads(path.read_text()):
                    break
            d = json.loads(path.read_text())
            if not ready(d, p):
                return ""
        error = ""
    except ValueError as exc:
        error = "REJECT " + str(exc) + " "
        d = json.loads(path.read_text())
    check = correction(d, p, log)
    if d["state"]["status"] != "running" and not check:
        log["done"] = True
    panel = display(d, p, log.get("seen", 0))
    log["cursor"] = len(d["log"])
    return error + check + " " + panel


def batch(
    size: int, p: str, lines: str, variant: str = "upkeep", letters: str = LETTERS
) -> None:
    root = ROOT.parent.parent / variant / "markers" / f"{size}-{p}.json"
    sheet = json.loads(root.read_text()) if root.exists() else {}
    requests = {}
    for line in lines.strip().splitlines():
        if not line.strip():
            continue
        key, _, req = line.strip().partition(" ")
        if len(key) != 1 or key not in letters or key in requests:
            raise ValueError("One line per table, first letter a..j then space")
        requests[key] = req
    start = time.monotonic()
    first = 0.0
    for _ in range(140):
        messages = []
        for letter in letters:
            name = f"{variant}-{size}{letter}"
            msg = at_table(
                name, p, requests.get(letter, ""), sheet.setdefault(letter, {})
            )
            if msg:
                messages.append(letter + " " + msg)
        if requests or messages:
            root.write_text(json.dumps(sheet))
        if messages and not first:
            first = time.monotonic()
        requests = {}
        left = sum(not sheet[c].get("done") for c in letters)
        if not left or (
            messages
            and (
                time.monotonic() - first > (0.15 if variant in WEEK_DEALS else 0.9)
                or len(messages) >= min(8, left)
                or any("REJECT" in m or "END " in m or "ANSWER " in m for m in messages)
            )
        ):
            for book in sheet.values():
                book["seen"] = book.get("cursor", 0)
            root.write_text(json.dumps(sheet))
            print("\n".join(messages))
            if not left:
                print("ALL FINISHED")
            break
        if time.monotonic() - start > 24:
            print("Waiting, poll with empty text.")
            break
        time.sleep(0.22)


def main() -> None:
    variants = {
        "hand5": HAND5,
        "hand7": OWN_TURN,
        "social": OWN_TURN,
        **dict.fromkeys(WEEK_DEALS, OWN_TURN),
        "control": OWN_TURN,
    }
    variant = sys.argv[1] if sys.argv[1] in variants else "upkeep"
    size = 4 if variant in variants else int(sys.argv[1])
    edition = "social7" if variant == "social" else "icon"
    if variant in WEEK_DEALS:
        edition = variant
    letters = WEEK_DEALS.get(variant, LETTERS)
    if variant == "hand7" and sys.argv[2] != "cards":
        if len(sys.argv) != 4 or sys.argv[3] not in list(LETTERS):
            raise ValueError("Specify one matched deal, a through j")
        letters = sys.argv[3]
    p = sys.argv[2]
    if size not in (2, 3, 4):
        raise ValueError("Bad size")
    if p == "new":
        (ROOT.parent.parent / variant / "markers").mkdir(parents=True, exist_ok=True)
        for letter in letters:
            i = LETTERS.index(letter)
            rematch(
                recording(f"{variant}-{size}{letter}"),
                240000 + size * 100 + i,
                edition,
                players=size,
                experiment=variants.get(variant, ""),
            )
    elif p == "cards":
        for k in PRINT:
            print(short(detail(k, edition)))
    elif p in tuple(f"P{i + 1}" for i in range(size)):
        batch(size, p, sys.stdin.read(), variant, letters)
    else:
        raise ValueError("No such seat")


if __name__ == "__main__":
    main()
