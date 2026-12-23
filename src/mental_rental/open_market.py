"""Open House v1. Bilateral furniture offers, one counter, atomic settlement."""

from collections import Counter
from dataclasses import asdict, dataclass, replace
from .bargaining import speakers
from .finished_rooms import Board, Design, board
from .model import Data, Rules, State
from .negotiation import Term, stage
from .open_house import require_house
from .planner import visible


@dataclass(frozen=True)
class Deal:
    seller: str
    buyer: str
    item: str
    amount: int  # Signed cash from buyer to seller. Negative means seller tops up.
    swap: str = ""

    def terms(self) -> tuple[Term, ...]:
        p, q = self.seller, self.buyer
        legs = [Term("hand", p, q, self.item)]
        if self.swap:
            legs.append(Term("hand", q, p, self.swap))
        if self.amount > 0:
            legs.append(Term("cash", q, p, self.amount))
        elif self.amount < 0:
            legs.append(Term("cash", p, q, -self.amount))
        return tuple(legs)


def settle(
    r: Rules, s: State, d: Design, deal: Deal, consent: tuple[str, ...]
) -> State:
    """Both parties consent to this exact version. No goals or future promises."""
    require_house(r, d)
    if s.status != "running" or consent != (deal.seller, deal.buyer):
        raise ValueError("Closed market or missing agreement")
    if not isinstance(deal.swap, str):
        raise ValueError("Unknown exchange piece")
    if type(deal.amount) is not int or (not deal.swap and deal.amount <= 0):
        raise ValueError("Expected a positive sale price or a furniture exchange")
    for k in (deal.item, deal.swap) if deal.swap else (deal.item,):
        if not isinstance(k, str) or k not in r.cards or not r.cards[k].rooms:
            raise ValueError("Exchange furnishings only")
    return stage(r, s, deal.terms())[0]


@dataclass(frozen=True)
class Fit:
    value: int
    room: str
    closes: bool
    gain: int


class Table:
    """All shared appraisals see the public board. Hand arguments belong to one actor."""

    def __init__(self, r: Rules, s: State, d: Design) -> None:
        self.r, self.d = r, d
        self.view = visible(s, "")
        self.b: Board = board(r, self.view, d)
        self.memory: Data = s.memory.get("open_market", {})
        self.short: Data = s.memory.get("last_short", {})
        self.counts: dict[str, Counter[str]] = {t: Counter() for t in r.rooms}
        self.stock: Counter[str] = Counter()
        for k, (owner, t) in s.installed.items():
            self.counts[t][owner] += r.cards[k].slots
            self.stock[owner] += 1
        self.quotes: dict[tuple[str, str], Fit] = {}

    def spare(self, p: str) -> int:
        me = self.view.players[p]
        due = (self.b.rent + 3) // 4
        reserve = (
            due if not self.view.actions[p] or self.view.strikes == 2 else due // 2
        )
        return max(0, me.cash - reserve)

    def fit(self, p: str, k: str) -> Fit:
        if (p, k) in self.quotes:
            return self.quotes[p, k]
        c = self.r.cards[k]
        best = Fit(0, "", False, 0)
        for t in c.rooms:
            room = self.r.rooms[t]
            if room.beds and t != self.view.players[p].room:
                continue
            counts = self.counts[t]
            free = room.slots - sum(counts.values())
            if free < c.slots:
                continue
            closes = free == c.slots
            gain = (
                self.d.bedroom(room.slots)
                if room.beds
                else self.d.share * int(closes or p not in counts)
            )
            if not room.beds and counts[p] + c.slots > max(
                (v for q, v in counts.items() if q != p), default=0
            ):
                gain += self.d.majority
            base = 4 if c.category == "Amenity" else 3
            value = (
                base
                - c.price
                + gain * (2 if closes else 1)
                - 2 * int(self.stock[p] >= self.d.tokens)
            )
            if value > best.value:
                best = Fit(value, t, closes, gain if closes else 0)
        self.quotes[p, k] = best
        return best

    def personal(self, p: str, k: str, hand: list[str]) -> int:
        c = self.r.cards[k]
        bonus = 0
        alternatives = 0
        for i in hand:
            if i == k:
                continue
            other = self.r.cards[i]
            g = other.goal
            if g:
                if (
                    g.get("room") in c.rooms
                    and g.get("type", c.category) == c.category
                    or g.get("slots_each") == c.slots
                    or ("installed_amenities" in g and c.category == "Amenity")
                ):
                    bonus += 2
            elif any(t in c.rooms for t in other.rooms) and other.slots <= c.slots:
                alternatives += 1
        return max(0, self.fit(p, k).value + bonus - min(2, alternatives))

    def risk(self, p: str, q: str, k: str, style: str) -> int:
        threat = self.b.points[q] + self.fit(q, k).gain
        return (
            int(threat > self.b.points[p])
            + 2 * int(threat >= self.d.target)
            + int(bool(self.short.get(q))) * (2 if style == "grudge" else 1)
        )

    def floor(self, p: str, q: str, k: str, hand: list[str], style: str) -> int:
        future = self.fit(q, k)
        synergy = future.closes and p in self.counts[future.room]
        pressure = self.view.players[p].cash < (self.b.rent + 3) // 4
        return max(
            1,
            self.personal(p, k, hand)
            + self.risk(p, q, k, style)
            - int(synergy)
            - int(pressure)
            - int(style == "broker"),
        )


def pitch(
    table: Table, p: str, hand: list[str], order: list[str], style: str
) -> tuple[Deal, int] | None:
    candidates: list[tuple[int, Deal, int]] = []
    for k in sorted(hand):
        if not table.r.cards[k].rooms or table.memory.get(k) == table.view.month:
            continue
        for q in order:
            if q == p or table.view.month == 12 and not table.view.actions[q]:
                continue
            prospect = table.fit(q, k)
            if not prospect.value:
                continue
            floor = table.floor(p, q, k, hand, style)
            ask = max(floor, (prospect.value + floor + 1) // 2)
            if floor > prospect.value + 1 or ask > table.view.players[q].cash:
                continue
            prior = table.memory.get(f"{p}/{k}/{q}")
            if (
                prior
                and prior[0] <= ask
                and prior[1] >= prospect.value
                and prior[2] >= table.spare(q)
            ):
                continue
            priority = (
                prospect.value
                - floor
                + int(prospect.closes)
                + int(q == table.view.active)
            )
            candidates.append((priority, Deal(p, q, k, ask), floor))
    if not candidates:
        return None
    _, deal, minimum = max(candidates, key=lambda row: row[0])
    return deal, minimum


def counter(table: Table, a: Deal, hand: list[str], style: str) -> Deal | None:
    """Bid from private use value. Reveal a return card only if it earns its place."""
    p, q = a.seller, a.buyer
    cap = table.personal(q, a.item, hand) - int(table.b.points[p] > table.b.points[q])
    if cap < 1:
        return None
    spare = table.spare(q)
    cash = min(cap, spare, a.amount)
    best = replace(a, amount=cash) if cash else None
    if style in ("hold", "combo"):
        return best
    surplus = cap - cash if cash else -1
    for k in sorted(hand):
        if not table.r.cards[k].rooms or table.memory.get(k) == table.view.month:
            continue
        credit = table.fit(p, k).value
        if credit < 1:
            continue
        loss = table.personal(q, k, hand) + table.risk(q, p, k, style)
        offer = max(a.amount - credit, -table.spare(p))
        if offer > spare or offer + loss > cap:
            continue
        gain = cap - loss - offer + int(style == "broker")
        if (
            gain > surplus
            or gain == surplus
            and offer < cash
            and not (best and best.swap)
        ):
            best = replace(a, amount=offer, swap=k)
            surplus = gain
    return best


def event(kind: str, deal: Deal, actor: str, reason: str) -> Data:
    return dict(
        event=kind,
        actor=actor,
        reason=reason,
        **asdict(deal),
        terms=[asdict(x) for x in deal.terms()],
    )


def counter_reason(t: Table, bid: Deal) -> str:
    if bid.swap:
        fit = t.fit(bid.seller, bid.swap)
        room = t.r.rooms[fit.room].name.lower()
        if fit.closes:
            return f"My piece would finish your {room}."
        if bid.amount < 0:
            return f"Mine fits your {room}. Cover the difference?"
        return f"How about something for the {room} instead?"
    if bid.amount == t.spare(bid.buyer):
        return "That's as high as I can go with rent due."
    if t.b.points[bid.seller] > t.b.points[bid.buyer]:
        return "You're ahead already. Give me a better price."
    return "I still have to pay to put this down."


def decision_reason(t: Table, a: Deal, bid: Deal | None, accepted: bool) -> str:
    if not accepted:
        if not bid:
            return "I'll pass. I'd have to give up too much."
        if t.short.get(a.buyer):
            return "After last month's broken promise, I need more."
        if t.b.points[a.buyer] + t.fit(a.buyer, a.item).gain >= t.d.target:
            return "I'd be handing you a shot at the win for too little."
        return "I'd rather keep my options open at that price."
    if bid and bid.swap:
        return "That gives me a new play without paying full price."
    if bid == a:
        return "That's within my budget. Deal."
    return "That covers what I need from this sale."


def bargain(
    r: Rules, s: State, t: Table, a: Deal, floor: int, style: str, log: list[Data]
) -> State:
    p, q, k = a.seller, a.buyer, a.item
    fit = t.fit(q, k)
    room = r.rooms[fit.room].name.lower()
    why = f"That fills the {room}." if fit.closes else f"You have space in the {room}."
    if fit.closes and p in t.counts[fit.room]:
        why = f"We both score if you finish the {room}."
    rows = [event("OFFER_CREATED", a, p, why)]
    bid = counter(t, a, s.players[q].hand, style)
    actor = q
    credit = 0
    if bid and bid != a:
        actor = p
        rows.append(event("COUNTEROFFER_CREATED", bid, q, counter_reason(t, bid)))
        if bid.swap:
            credit = t.personal(p, bid.swap, s.players[p].hand)
    if bid and bid.amount + credit >= floor:
        out = settle(r, s, t.d, bid, (p, q))
        rows.append(
            event("TRADE_COMMITTED", bid, actor, decision_reason(t, a, bid, True))
        )
        update: Data = {item: s.month for item in (k, bid.swap) if item}
    else:
        rows.append(
            event("OFFER_REJECTED", bid or a, actor, decision_reason(t, a, bid, False))
        )
        out = replace(s)
        update = {f"{p}/{k}/{q}": (a.amount, fit.value, t.spare(q))}
    out.memory = {**s.memory, "open_market": {**t.memory, **update}}
    log.extend(rows)
    return out


def market(
    r: Rules, s: State, d: Design, tactics: dict[str, str], log: list[Data]
) -> State:
    require_house(r, d)
    if s.status != "running" or not r.scenario.get("open_trading"):
        raise ValueError("Requires live Open House trading")
    if s.month == 12 and not s.active:
        return s
    t = Table(r, s, d)
    order = [p for p in speakers(r, s) if tactics.get(p) != "solo"]
    for p in order:
        style = tactics.get(p, "normal")
        if style in ("hold", "combo"):
            continue
        choice = pitch(t, p, s.players[p].hand, order, style)
        if choice:
            a, floor = choice
            return bargain(r, s, t, a, floor, tactics.get(a.buyer, "normal"), log)
    return s
