"""Housemates 1. A matched economics and movement probe, not a chat simulator."""

from dataclasses import dataclass, replace
from copy import deepcopy
from .house_rules import Table, PLAYERS, rent, log, finish_week
from .marketplace import initial, change, PRICE
from .plus import DECK

ROOMS = "KLSGM"
BASE = {"K": 4, "L": 0, "S": 6, "G": 0, "M": 0}
# One effect per item. Preserve identity and distribute templates equally per room.
EFFECT = {
    u: ("score", "share", "earn", "split")[j % 4]
    for room in "KLSG"
    for j, u in enumerate(k for k, c in DECK.items() if c.day == room)
}
CASH = {"score": 0, "share": 0, "earn": 5, "split": 3}
VP = {"score": 2, "share": 1, "earn": 0, "split": 0}
WEIGHT = (0.14, 0.30, 0.48, 0.22)


@dataclass(frozen=True)
class Move:
    room: str
    fee: int = 0
    slot: int = 0
    source: str = ""
    cards: tuple[str, ...] = ()


def previous(g: Table, p: int) -> str:
    return next(
        (
            str(e["room"])
            for e in reversed(g.events)
            if e["kind"] == "visit" and e["actor"] == p
        ),
        "",
    )


def legal(g: Table, p: int, r: str) -> bool:
    return (
        g.result is None
        and g.active == p
        and r in BASE
        and len(g.visits.get(r, [])) < 2
        and (not g.rules.edition.endswith("-rotate") or previous(g, p) != r)
    )


def matching(g: Table, p: int, r: str) -> list[str]:
    return [u for u in g.beds[p] if DECK[u].day == r]


def resolve(g: Table, pair: list[int], r: str, cards: tuple[str, ...]) -> int:
    if len(cards) != 2:
        raise ValueError("One selection per player, empty only without a match")
    additions = 0
    for p, u in zip(pair, cards, strict=True):
        if u not in (matching(g, p, r) or [""]):
            raise ValueError("Choose a matching item")
        if not u:
            continue
        effect = EFFECT[u]
        for q in pair if effect in ("split", "share") else [p]:
            g.cash[q] += CASH[effect]
            g.vp[q] += VP[effect]
            additions += 1
    return additions


def step(table: Table, p: int, m: Move) -> Table:
    """Atomic agreed visit. A positive fee goes from guest to host."""
    r = m.room
    if not legal(table, p, r) or not 0 <= m.slot <= 3:
        raise ValueError("Illegal visit")
    g = deepcopy(table, {id(table.events): table.events.copy()})
    seats = g.visits.setdefault(r, [])
    host = seats[0] if seats else 0
    if host:
        g.cash[p] -= m.fee
        g.cash[host] += m.fee
        if min(g.cash.values()) < 0:
            raise ValueError("Cannot afford seat")
    elif m.fee or m.cards:
        raise ValueError("Solo visit")
    seats.append(p)
    g.cash[p] += BASE[r]
    g.vp[p] += int(r == "L")
    item = change(g, p, r, m.slot, m.source)
    adds = resolve(g, seats, r, m.cards) if host else 0
    log(
        g,
        p,
        "visit",
        room=r,
        host=host,
        fee=m.fee,
        cards=m.cards,
        updates=adds,
        vp=g.vp.copy(),
        cash=g.cash.copy(),
        **item,
    )
    if sum(map(len, g.visits.values())) == 4:
        finish_week(g)
    return g


def funding(g: Table) -> None:
    # Favourable coordinated benchmark. Skip unfundable bills. No private reads.
    paid = dict.fromkeys(PLAYERS, 0)
    if sum(g.cash.values()) >= 32:
        for _ in range(32):
            q = min(
                (p for p in g.order[1:] + g.order[:1] if paid[p] < g.cash[p]),
                key=paid.__getitem__,
            )
            paid[q] += 1
    for q in PLAYERS:
        rent(g, q, f"p{paid[q]}", "")
    for q in PLAYERS:
        rent(g, q, str(paid[q]), "")


def value(g: Table, p: int, offset: int) -> float:
    return WEIGHT[(p - 1 + offset) % 4] + (
        0.38 if sum(g.cash.values()) < 12 and g.week < 10 else 0
    )


def pick(g: Table, p: int, r: str, offset: int) -> str:
    w = value(g, p, offset)

    def utility(u: str) -> float:
        e = EFFECT[u]
        return (VP[e] + w * CASH[e]) * (1.25 if e in ("share", "split") else 1)

    return max(matching(g, p, r), key=utility, default="")


def benefit(g: Table, p: int, q: int, r: str, offset: int) -> float:
    w = value(g, p, offset)
    score = 0.0
    for owner in (p, q):
        u = pick(g, owner, r, offset)
        if u and (owner == p or EFFECT[u] in ("share", "split")):
            score += VP[EFFECT[u]] + w * CASH[EFFECT[u]]
    return score


def shop(g: Table, p: int, r: str, offset: int) -> tuple[Move, float]:
    best = (Move(r), 0.0)
    for i, old in enumerate(g.beds[p], 1):
        for source in "ab" if r == "G" else "KLSG":
            new = g.piles["G" if r == "G" else source][int(source == "b")]
            net = 0 if r == "G" else PRICE[old] // 2 - PRICE[new]
            if g.cash[p] + net < 0:
                continue
            others = [DECK[u].day for u in g.beds[p] if u != old]
            diversity = int(DECK[new].day not in others) - int(
                DECK[old].day not in others
            )
            delta = diversity * 1.5 + value(g, p, offset) * net
            if delta > best[1]:
                best = Move(r, slot=i, source=source), delta
    return best


def options(g: Table, p: int, offset: int) -> list[tuple[float, Move]]:
    choices = []
    w = value(g, p, offset)
    for r in ROOMS:
        if not legal(g, p, r):
            continue
        base = BASE[r] * w + int(r == "L")
        seats = g.visits.get(r, [])
        if not seats:
            m, gain = shop(g, p, r, offset) if r in "GM" else (Move(r), 0.0)
            later = [
                q
                for q in g.order[g.order.index(p) + 1 :]
                if not g.rules.edition.endswith("-rotate") or previous(g, q) != r
            ]
            chance = max((benefit(g, p, q, r, offset) for q in later), default=0.0)
            choices.append((base + gain + 0.65 * chance, m))
        else:
            h = seats[0]
            gain = benefit(g, p, h, r, offset)
            theirs = benefit(g, h, p, r, offset)
            fee = round((gain - theirs) / 2)
            fee = max(-g.cash[h], min(g.cash[p], fee))
            if theirs + fee * value(g, h, offset) < 0.1:
                continue
            cards = (pick(g, h, r, offset), pick(g, p, r, offset))
            choices.append((base + gain - fee * w, Move(r, fee, cards=cards)))
    return choices


def play(i: int, rotate: bool, offset: int) -> Table:
    g = initial(i)
    g.rules = replace(
        g.rules, edition="housemates-1" + ("-rotate" if rotate else "-free")
    )
    while g.result is None:
        funding(g)
        while g.phase == "visit":
            p = g.active
            _, m = max(options(g, p, offset), key=lambda x: x[0])
            g = step(g, p, m)
    return g
