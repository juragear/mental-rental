"""A compact text view and explicit move addresses for trusted tabletop players."""

from .bedroom_cards import get_card, reward, social_effect
from .bedrooms import COMMON, Home, moves
from .model import Data
from .variety_print import PAIR_EDITIONS, VARIETY_EDITIONS, power, PRINT, ALTERNATIVES
from .variety_print import SINGLE_POWER_EDITIONS, support_label
from .housemates import pledges, rent_memory

ROOMS = dict(zip("KLBYG", COMMON, strict=True))


def _icon(k: str, e: str) -> str:
    return f" [support {label}]" if (label := support_label(k, e)) else ""


def face(k: str, e: str) -> str:
    c = get_card(k, e)
    if e in VARIETY_EDITIONS:
        text = f"{k} {c.name} ${c.price}/{c.slots} {c.supplies}"
        if k in ALTERNATIVES:
            return text + " +" + power(k, e)
        return text + ("<" + c.needs if c.needs else "") + _icon(k, e)
    return k[:3] + c.supplies + ("<" + c.needs if c.needs else "")


def gain(v: tuple[int, int, int]) -> str:
    return "".join(f"{n}{unit}" for n, unit in zip(v, "v$d") if n) or "-"


def detail(k: str, e: str) -> str:
    c = get_card(k, e)
    where = "".join(t for t, r in {"H": "home", **ROOMS}.items() if r in c.places)
    label = f"{k} {c.name}"
    if c.slots:
        label += f" ${c.price}/{c.slots}{where} {c.supplies}"
    if e in VARIETY_EDITIONS:
        return (
            label
            + ("<" + c.needs + " " if c.needs else " +")
            + power(k, e)
            + _icon(k, e)
        )
    if c.needs:
        pay = reward(c, True, e)
        private = reward(c, False, e)
        label += f"<{c.needs}={gain(pay)}"
        if c.slots and private != pay:
            label += f"(H{gain(private)})"
        if b := social_effect(k, e):
            label += f"+{gain(b.bonus)}/{gain(b.partner)}"
    return label


def table(s: Home) -> str:
    seats = []
    for p in s.seats:
        items = ",".join(face(k, s.edition) for k in s.rooms[p])
        seats.append(f"{p} ${s.cash[p]} {s.points[p]}v [{items}]")
    rooms = []
    for code, room in ROOMS.items():
        items = ",".join(face(k, s.edition) for k in s.rooms[room])
        here = "".join(s.doors.get(room, []))
        rooms.append(f"{code}[{items}]{here}")
    if s.edition == "initiative":
        seats.append(f"First {s.starter}")
    return " ".join(seats) + "\n" + " ".join(rooms)


def _pending(pending: Data, p: str, edition: str) -> str:
    if pending["player"] != p:
        return "Awaiting a card decision from " + pending["player"]
    opts = pending["options"]
    choices = " / ".join(opts) if opts else f"{pending['low']}..{pending['high']}"
    referenced = [
        k
        for k, (name, _) in PRINT.items()
        if name in pending["prompt"] or k in opts or k in pending["context"]
    ]
    return "\n".join(
        [
            pending["context"],
            f"Your cash ${pending['cash']}, hand " + " ".join(pending["hand"]),
            "ANSWER " + pending["prompt"] + " Choose " + choices,
            *(detail(k, edition) for k in referenced),
        ]
    )


def _pair_hints(s: Home) -> str:
    """Compact guide to available matches, without choosing an action or peeking at draws."""
    by_room: dict[str, set[str]] = {}
    labels = {r: code for code, r in ROOMS.items()}
    for m in moves(s):
        for v in m["visits"]:
            if not (pairs := v.get("pairs")):
                continue
            code = labels[m["room"]]
            effects = "+".join(sorted(x["effect"] for x in pairs))
            if m["card"]:
                effects += " via " + ("@" if "install" in m else "") + m["card"]
            by_room.setdefault(code, set()).add(effects)
    if not by_room:
        return ""
    summary = [k + " " + ", ".join(sorted(by_room[k])) for k in sorted(by_room)]
    return "Multi-pair options, order yours: " + " | ".join(summary)


def panel(d: Data, p: str, *, verbose: bool = False) -> str:
    """Visible supplies, my own cards, public offers, chat and revealed payments."""
    s = Home(**d["state"])
    logs = d["log"][d["seen"].get(p, 0) :]
    if s.status != "running":
        return "\n".join(logs + [f"END {s.winner or 'evicted'} {s.points}"])
    action = s.active or ("SEALED" if p in d["sealed"] else "BID")
    lines = logs + [
        f"{s.stamp} {action} rent{s.rent} strikes{s.strikes} left{len(s.deck)}",
        table(s),
    ]
    if s.edition in VARIETY_EDITIONS:
        lines.append(
            "Rent pledges "
            + str(pledges(d["log"], s.month))
            + (" · Top discard " + s.discard[-1] if s.discard else "")
        )
        if past := rent_memory(d.get("rent_history", []), s.stamp[0]):
            lines.append(past)
    if "pending" in d:
        return "\n".join([*lines, _pending(d["pending"], p, s.edition)])
    if s.active == p:
        if s.edition in PAIR_EDITIONS and (hint := _pair_hints(s)):
            lines.append(hint)
        known = [] if verbose else d.setdefault("shown", {}).setdefault(p, [])
        lines.append("Hand " + " ".join(s.hands[p]))
        for k in s.hands[p]:
            if k not in known:
                lines.append(detail(k, s.edition))
                known.append(k)
        for k, offer in d["offers"].items():
            lines.append(
                f"Sale {offer['seller']} ${offer['amount']} " + detail(k, s.edition)
            )
    return "\n".join(lines)


def _matches(v: Data, address: str, edition: str) -> bool:
    pairs = v.get("pairs", [v])
    requested = address.split("+")
    if len(requested) != len(pairs):
        return False
    if edition in SINGLE_POWER_EDITIONS:
        requested[1:] = sorted(requested[1:])
    for spec, pair in zip(requested, pairs, strict=True):
        effect, sep, source = spec.partition("~")
        if effect != pair["effect"] or (sep and source != pair["item"]):
            return False
    return True


def resolve_play(s: Home, p: str, request: str) -> list[str]:
    """Visit, optional install location and exact item, returns, optional effect."""
    address, _, chat = request.partition(" ")
    place, *details = address.split("/")
    room = {"W": "", "H": p, **ROOMS}.get(place)
    if room is None or s.active != p or len(details) > 3:
        raise ValueError("Wait for your turn or check the move address")
    item, returns, effect = (details + ["", "", ""])[:3]
    if any(k.startswith("~") or k.endswith("~") for k in effect.split("+")):
        raise ValueError("Use effect~source to specify a supply")
    dest = room
    if item.startswith("@"):
        dest, item = p, item[1:]
        if not item or room not in COMMON:
            raise ValueError("Use @ with a bedroom item and a shared room")
    if not room and details or not item and returns:
        raise ValueError("Invalid Work or Draw")
    for m in moves(s):
        if m["room"] != room or m["card"] != item or m.get("install", room) != dest:
            continue
        if sorted(m["returns"]) != sorted(returns.split(",") if returns else []):
            continue
        num = str(m["index"])
        if effect:
            match = next(
                (
                    i
                    for i, v in enumerate(m["visits"])
                    if _matches(v, effect, s.edition)
                ),
                None,
            )
            if match is None:
                break
            num += f".{match}"
        return ["play", num, chat] if chat else ["play", num]
    raise ValueError("Check room, cash, slots, item IDs and matching effect")
