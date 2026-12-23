"""Open House 1.0. Consent, one visible visitor per room and a paid final bill."""

from collections import Counter
from dataclasses import dataclass, replace

from .card_trial import delivery, reward
from .engine import check, eligible, install, owned, placements, price
from .finished_rooms import Design, advance, available, board, prepare, rank
from .model import Data, Rules, State
from .planner import clone
from .room_rent import Bill, resolve
from .territory import Action

VERSION = "open-house-1"
DESIGN = Design(target=16, base=20, increase=3, private=2, private_step=1)


@dataclass(frozen=True)
class Clearance:
    """Current cash is binding. Cover is a public promise in the rent discussion."""

    owner: str
    cash: int = 0
    cover: int = 0


@dataclass(frozen=True)
class Visit:
    item: str
    owner: str
    fee: int = 0
    consent: bool = False


def prepare_house(base: Rules, d: Design = DESIGN) -> Rules:
    if base.scenario.get("card_trial", {}).get("variant") != "open":
        raise ValueError("Requires the Open House furniture set")
    r = prepare(base, d)
    r.scenario["open_house"] = VERSION
    return r


def require_house(r: Rules, d: Design) -> None:
    if r.scenario.get("open_house") != VERSION or r.scenario.get(
        "finished_rooms"
    ) != vars(d):
        raise ValueError("Mismatched Open House version or parameters")


def free(s: State, d: Design, p: str) -> int:
    return available(d, s, p, Counter(s.memory.get("doors", {}).values()))


def options(r: Rules, s: State, d: Design) -> list[Action]:
    """Return requests, including placements whose owners must first agree."""
    require_house(r, d)
    if not (p := s.active):
        return []
    result = [Action("Work")]
    if s.decks["furnishings"]:
        result.append(Action("Draw", mode="furnishings"))
    else:
        result.append(Action("Home"))
    stock = owned(s, p)
    spare = free(s, d, p)
    for k in sorted(s.players[p].hand):
        if not r.cards[k].rooms:
            continue
        for a in placements(r, s, p, k):
            if a.mode not in ("", "agreed"):
                continue
            if r.rooms[a.room].beds and a.room != s.players[p].room:
                continue
            if spare > 0 or any(i in stock for i in a.returns):
                result.append(a)
            else:
                result.extend(
                    replace(a, returns=a.returns + (i,)) for i in sorted(stock)
                )
    return result


def clearing(
    s: State, p: str, a: Action, terms: tuple[Clearance, ...], cost: int
) -> None:
    if tuple(x.owner for x in terms) != a.approvals:
        raise ValueError("All affected owners must accept the final terms")
    if any(type(n) is not int or n < 0 for x in terms for n in (x.cash, x.cover)):
        raise ValueError("Invalid clearance terms")
    if cost + sum(x.cash for x in terms) > s.players[p].cash:
        raise ValueError("Cannot afford installation and payments")
    promises = list(s.memory.get("cover", []))
    for x in terms:
        s.players[p].cash -= x.cash
        s.players[x.owner].cash += x.cash
        if x.cover:
            promises.append((p, x.owner, x.cover))
    s.memory = {**s.memory, "cover": promises}


def visit_room(r: Rules, s: State, d: Design, p: str, v: Visit) -> Data:
    """Private helper for a staged home turn. The doorway stays occupied even after a move."""
    if v.item not in s.installed or free(s, d, p) < 1:
        raise ValueError("Missing piece or spare token")
    host, t = s.installed[v.item]
    doors = s.memory.get("doors", {})
    if host != v.owner or t in doors or r.cards[v.item].category != "Amenity":
        raise ValueError("Wrong owner, occupied room or not an amenity")
    if type(v.fee) is not int or not 0 <= v.fee <= s.players[p].cash:
        raise ValueError("Invalid visit fee")
    if (host == p and v.fee) or (
        host != p and (r.rooms[t].beds or v.consent is not True)
    ):
        raise ValueError("Guest needs a shared room and the owner's agreement")
    effect = reward(r, s, p, v.item, d.uplift * int(t in board(r, s, d).full))
    if effect.refund:
        raise ValueError("Open House has no token refunds")
    s.players[p].cash += effect.cash - v.fee
    s.players[host].cash += v.fee
    rec: Data = dict(item=v.item, room=t, host=host, fee=v.fee)
    delivery(s, p, v.item, effect, rec)
    s.memory = {**s.memory, "doors": {**doors, t: p}}
    return rec


def stage_home(
    r: Rules,
    s: State,
    d: Design,
    a: Action,
    terms: tuple[Clearance, ...] = (),
    visit: Visit | None = None,
) -> tuple[State, Data]:
    """Validate the whole move on a private copy. No cost on failure or peeking at draws."""
    p = s.active
    if not p or a not in options(r, s, d) or (a.kind == "Work" and visit):
        raise ValueError("Illegal turn")
    t = clone(s)
    cost = price(r, s, a) if a.kind == "Play" else 0
    clearing(t, p, a, terms, cost)
    if a.kind == "Work":
        t.players[p].cash += 8
    elif a.kind == "Draw":
        t.decks["furnishings"] = s.decks["furnishings"][1:]
        t.players[p].hand.append(s.decks["furnishings"][0])
    elif a.kind == "Play":
        install(r, t, p, a)
    receipt = visit_room(r, t, d, p, visit) if visit else {}
    check(r, t)
    if free(t, d, p) < 0:
        raise ValueError("Overspent tokens")
    return advance(t, p), dict(
        player=p,
        action=a.kind,
        room=a.room,
        cost=cost,
        returns=a.returns,
        card=s.decks["furnishings"][0] if a.kind == "Draw" else a.card,
        clearance=[vars(x).copy() for x in terms],
        visit=receipt,
    )


def inspect_house(
    r: Rules, s: State, d: Design, promises: dict[str, int], bids: dict[str, int]
) -> tuple[State, Bill]:
    require_house(r, d)
    if s.status != "running" or s.active or s.round != 2 or s.seat != 4:
        raise ValueError("Expected inspection")
    t = clone(s)
    j = (s.month - 1) % 4
    order = s.order[j:] + s.order[:j]
    bill = resolve(
        order,
        {p: v.cash for p, v in s.players.items()},
        board(r, s, d).rent,
        promises,
        bids,
    )
    t.strikes += int(bool(bill.short))
    for p, pl in t.players.items():
        pl.cash -= bill.paid[p]
    for p, pl in t.players.items():
        goals = [i for i in pl.hand if r.cards[i].goal and eligible(r, t, p, i)]
        if goals and not bill.short:
            k = max(goals, key=lambda i: r.cards[i].vp)
            pl.banked.append(k)
            pl.hand.remove(k)
    b = board(r, t, d)
    if t.strikes >= 3 or (s.month == 12 and bill.short):
        t.status = "evicted"
    elif not bill.short and (max(b.points.values()) >= d.target or t.month == 12):
        t.status = "survived"
        t.winner = max(t.order, key=lambda p: rank(r, t, b, p))
    else:
        t.month += 1
        t.round, t.seat = 1, 0
        t.actions = dict.fromkeys(t.order, 2)
        t.talk.clear()
    blame = {
        p: sum(bids.values()) < bill.rent <= sum(v.cash for v in s.players.values())
        and bids[p] < promises[p]
        for p in s.order
    }
    t.memory = {**t.memory, "doors": {}, "cover": [], "last_short": blame}
    check(r, t)
    return t, bill
