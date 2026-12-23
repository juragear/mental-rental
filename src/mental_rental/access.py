"""Owner access v1. Cash proxies for furniture effects and full-room powers."""

from collections import Counter
from dataclasses import dataclass, field
from .model import Rules, State, Data
from .territory import control, slots
from .social import trust


@dataclass
class Access:
    mode: str
    seat: str
    tactic: str
    log: list[Data] = field(default_factory=list)

    def __post_init__(self) -> None:
        if (
            self.mode not in ("legacy", "flat", "mixed", "no_bonus")
            or self.tactic
            not in ("normal", "hold", "deny", "landlord", "free", "premium", "amenity")
            or self.seat not in ("P1", "P2", "P3", "P4")
        ):
            raise ValueError("Unsupported access trial")


def beneficiary(r: Rules, s: State, p: str, room: str) -> str | None:
    host = control(r, s, room)
    if host == p or sum(slots(r, s, room).values()) != r.rooms[room].slots:
        return None
    return host


def activate(
    r: Rules,
    s: State,
    p: str,
    k: str,
    used: set[str],
    value: int,
    fee: int | None,
    bonus: bool,
) -> str | None:
    if k in used or k not in s.installed or p not in s.players:
        raise ValueError("Unavailable visit")
    owner, room = s.installed[k]
    if (
        fee is None
        or fee < 0
        or fee > s.players[p].cash
        or (owner == p and fee)
        or (owner != p and r.rooms[room].tag == "Bedroom")
    ):
        raise ValueError("Missing or invalid owner agreement")
    host = beneficiary(r, s, p, room) if bonus else None
    s.players[p].cash += value - fee
    s.players[owner].cash += fee
    if host:
        s.players[host].cash += 1
    used.add(k)
    return host


def quote(
    s: State, p: str, owner: str, value: int, alt: int, x: Access
) -> tuple[int | None, int | None]:
    if owner == x.seat and x.tactic == "deny":
        return None, None
    ask = 1 + int(value >= 4 or trust(s, owner, p) < 0)
    if owner == x.seat and x.tactic in ("free", "premium"):
        ask = 0 if x.tactic == "free" else value - 1
    bid = min(s.players[p].cash, value - alt - 1)
    if bid >= ask:
        return ask, ask
    return ask, bid if bid >= 1 and trust(s, owner, p) >= 0 and not (
        owner == x.seat and x.tactic == "premium"
    ) else None


def access_visit(
    r: Rules,
    s: State,
    p: str,
    used: set[str],
    reward: int,
    stats: Counter[str],
    x: Access,
) -> None:
    own: list[tuple[int, str]] = []
    guests: list[tuple[int, str]] = []
    for k, (owner, room) in sorted(s.installed.items()):
        if k in used or (owner != p and r.rooms[room].tag == "Bedroom"):
            continue
        value = reward + 2 * int(
            x.mode in ("mixed", "no_bonus") and r.cards[k].category == "Amenity"
        )
        (own if owner == p else guests).append((value, k))
    alt, card = max(own, default=(0, ""))
    fee = 0
    ask: int | None = 0
    if guests and max(guests)[0] > alt:
        value, k = max(guests)
        owner = s.installed[k][0]
        stats["requests"] += 1
        ask, deal = quote(s, p, owner, value, alt, x)
        x.log.append(
            dict(
                month=s.month,
                player=p,
                owner=owner,
                item=k,
                value=value,
                alternative=alt,
                ask=ask,
                agreed=deal,
            )
        )
        if deal is not None:
            alt, card, fee = value, k, deal
            stats["counter"] += int(ask != fee)
            stats["fees"] += fee
            stats["paid"] += int(fee > 0)
    if card:
        owner, room = s.installed[card]
        host = activate(r, s, p, card, used, alt, fee, x.mode != "no_bonus")
        stats["visits"] += 1
        stats["guest"] += int(owner != p)
        stats["bonus"] += int(bool(host))
        stats["double"] += int(host == owner and fee > 0)
        stats["third"] += int(bool(host) and host != owner)


def observe(r: Rules, s: State, x: Access, stats: Counter[str]) -> None:
    counts: Counter[str] = Counter()
    for room, tile in r.rooms.items():
        if tile.tag == "Bedroom":
            continue
        host = control(r, s, room)
        full = sum(slots(r, s, room).values()) == tile.slots
        if host:
            counts[host] += 1
            stats["controlled"] += 1
            stats["full"] += int(full)
        elif full:
            stats["tied"] += 1
    stats["seat_control"] += counts[x.seat]
    stats["majority"] += int(max(counts.values(), default=0) >= 3)
