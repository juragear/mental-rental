"""Marketplace 1. Single room cards and automatic room income."""

from copy import deepcopy
from dataclasses import replace
import re
from . import house_rules as h
from .plus import DECK, ROOMS

EDITION = "marketplace-1"
INCOME = {"K": 3, "L": 3, "G": 3, "S": 6, "M": 0}
KITCHEN = 3
LOUNGE = 1
# One price per physical card, grouped in catalogue order.
VALUES = {
    "K": (8, 10, 6, 8, 4, 8, 10, 6, 4, 4, 12, 12),
    "L": (10, 6, 12, 6, 8, 6, 4, 4, 12, 8, 10, 10),
    "G": (6, 4, 10, 4, 8, 8, 10, 12, 6, 8, 6, 4),
    "S": (4, 8, 4, 12, 10, 6, 10, 6, 8, 8, 10, 12),
}
PRICE = {
    u: price
    for r, values in VALUES.items()
    for u, price in zip((k for k, c in DECK.items() if c.day == r), values, strict=True)
}


def initial(i: int) -> h.Table:
    g = h.initial(i)
    g.rules = replace(g.rules, edition=EDITION, wage=0)
    return g


def change(g: h.Table, p: int, r: str, s: int, source: str) -> dict:
    if not s and not source:
        return dict(moved="", taken="", net=0, source="")
    if not s or not source or r not in ("G", "M"):
        raise ValueError("Only G1a/G2b or M1K etc can exchange")
    if r == "G" and source in ("a", "b"):
        pile = g.piles["G"]
        index = int(source == "b")
    elif r == "M" and source in ROOMS:
        pile = g.piles[source]
        index = 0
    else:
        raise ValueError("G uses a or b, M uses K L G S")
    old, new = g.beds[p][s - 1], pile[index]
    net = 0 if r == "G" else PRICE[old] // 2 - PRICE[new]
    if g.cash[p] + net < 0:
        raise ValueError("Insufficient money for market")
    g.cash[p] += net
    g.beds[p][s - 1] = pile.pop(index)
    pile.append(old)
    return dict(moved=old, taken=new, net=net, source=source)


def matching(g: h.Table, p: int, r: str) -> list[str]:
    return [DECK[u].reward for u in g.beds[p] if DECK[u].day == r]


def visit(g: h.Table, p: int, cmd: str, chat: str) -> None:
    m = re.fullmatch("([KLGSM])(?:([1-3])([abKLGS]))?(?:/(.+))?", cmd)
    if not m or g.active != p:
        raise ValueError("Use K, L, S, G1a, M1K etc on your visit")
    r, s, source, door = m.groups()
    offer = h.enter(g, p, r)
    if offer and door:
        raise ValueError("Only first chair can post terms")
    host = offer.seller if offer else 0
    t = offer.terms if offer else h.Terms(0)
    g.visits.setdefault(r, []).append(p)
    base = len(matching(g, p, r))
    g.vp[p] += base
    g.cash[p] += INCOME[r]
    changed = change(g, p, r, int(s or 0), source or "")
    stars = {}
    share = 0
    if host:
        g.doors.pop(r, None)
        share = KITCHEN if r == "K" else 0
        for q in (p, host):
            rewards = matching(g, q, r)
            stars[q] = rewards.count("*") + int(q == host and r == "L") * LOUNGE
            g.vp[q] += stars[q]
            share += rewards.count("$") * g.rules.split
        for q in (p, host):
            g.cash[q] += share
    if door:
        h.post(g, p, r, door)
    h.log(
        g,
        p,
        "visit",
        chat,
        room=r,
        host=host,
        slot=int(s or 0),
        door=door or "",
        negotiated=bool(offer and offer.reply),
        price=t.price,
        give=t.give,
        take=t.take,
        suns=base,
        stars=stars,
        share=share,
        income=INCOME[r],
        **changed,
    )
    if sum(map(len, g.visits.values())) == 4:
        h.finish_week(g)


def stage(table: h.Table, p: int, line: str) -> h.Table:
    if (
        table.rules.edition != EDITION
        or type(p) is not int
        or p not in h.PLAYERS
        or table.result is not None
    ):
        raise ValueError("Invalid table or seat")
    cmd, _, chat = line.strip().partition(" ")
    if table.phase == "pay" or cmd == "say" or table.offer:
        return h.stage(table, p, line)
    g = deepcopy(table, {id(table.events): table.events.copy()})
    if g.entry:
        visit(g, p, cmd, chat)
    elif cmd.startswith("?"):
        h.propose(g, p, cmd, chat, "KLGSM")
    elif g.phase == "promise":
        h.rent(g, p, cmd, chat)
    elif p != g.active and re.fullmatch("[KLGSM]/.+", cmd):
        h.post(g, p, cmd[0], cmd[2:])
        h.log(g, p, "door", chat, room=cmd[0], door=cmd[2:])
    else:
        visit(g, p, cmd, chat)
    return g
