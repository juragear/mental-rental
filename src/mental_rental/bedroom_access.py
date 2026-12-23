"""Last-seat bargains. Offers concern someone's next action, never a reservation."""

from dataclasses import dataclass, field, replace
from .bedroom_play import Choice, choices
from .bedrooms import COMMON, SEATS, Home
from .model import Data
from .room_rent import propose_even_total

NAMES = {
    "R05": "kitchen",
    "R06": "living room",
    "R07": "bathroom",
    "R08": "laundry",
    "R09": "garage",
}


@dataclass(frozen=True)
class Profile:
    shared: bool
    solo: str = ""
    confined: bool = False
    bluff: bool = True
    market: bool = True
    access: bool = True
    skip_access: str = ""
    skip_market: str = ""
    honest: str = ""

    def __post_init__(self) -> None:
        if any(
            p and p not in SEATS
            for p in (self.skip_market, self.skip_access, self.honest)
        ):
            raise ValueError("Unknown profile seat")
        if self.solo and self.solo not in SEATS or self.confined and not self.solo:
            raise ValueError("Expected a single valid solo seat")


@dataclass
class History:
    # Public record only. A low bid isn't necessarily an intentional breach.
    distrust: dict[tuple[str, str], int] = field(default_factory=dict)
    exposed: set[str] = field(default_factory=set)
    deals: list[Data] = field(default_factory=list)
    bids_short: dict[str, int] = field(default_factory=dict)


def best(options: list[Choice]) -> Choice:
    return max(options, key=lambda c: c.score)


def outside(options: list[Choice], room: str) -> Choice:
    return max((c for c in options if c.move["room"] != room), key=lambda c: c.score)


def terms(records: list[Data], p: str) -> int:
    return sum(d["price"] * ((d["buyer"] == p) - (d["seller"] == p)) for d in records)


def worth(c: Choice, fallback: Choice) -> int:
    """Policy appraisal in rent dollars. A point is worth about five dollars."""
    return max(0, (c.score - fallback.score + 10) // 20)


def value_of_access(s: Home, room: str, shared: bool, h: History) -> int:
    """The prospective buyer knows their own cards and how long until rent."""
    p = s.active
    options = choices(s, shared, commitment=terms(h.deals, p))
    c = best(options)
    if c.move["room"] != room:
        return 0
    gain = worth(c, outside(options, room))
    paid = 0
    for previous in h.deals:
        if (
            previous["buyer"] == p
            and previous["turn"] // 4 == s.turn // 4
            and previous["room"] == room
        ):
            gain = min(gain, paid + previous["limit"])
            paid += previous["price"]
    gain -= paid
    if gain <= 0:
        return 0
    income = c.move["visits"][c.visit]["cash"] if c.visit is not None else 0
    # A first-circuit buyer can still work on their second turn.
    funds = s.cash[p] - c.move["cost"] + income + 8 * int(s.turn < 4)
    spare = funds - (s.rent + 3) // 4 - terms(h.deals, p)
    return max(0, min(spare, gain))


def proposed(s: Home, room: str, style: Profile, h: History) -> tuple[str, int]:
    """First interested later player responds. Compare intentions, never private hands."""
    end = (s.turn // 4 + 1) * 4
    for turn in range(s.turn + 1, end):
        future = replace(s, turn=turn)
        if future.active in (style.solo, style.skip_access):
            continue
        amount = value_of_access(future, room, style.shared, h)
        if amount:
            return future.active, amount
    return "", 0


def quote(s: Home, options: list[Choice], buyer: str, h: History) -> tuple[int, int]:
    """Active player quotes from their own opportunity cost and observable risk."""
    seller = s.active
    c = best(options)
    alt = outside(options, c.move["room"])
    loss = worth(c, alt)
    risk = h.distrust.get((seller, buyer), 0)
    urgent = s.points[buyer] >= 14 and s.points[buyer] >= s.points[seller]
    floor = max(1, loss) + risk + int(urgent)
    # Ask a premium if the buyer has room to pay. Known false ceilings get challenged.
    ask = floor + int(s.cash[buyer] > s.cash[seller] or buyer in h.exposed)
    return floor, ask


def bargain(s: Home, options: list[Choice], style: Profile, h: History) -> Data:
    """One nonbinding rent offer and at most one counter, never a fee in the rules."""
    p = s.active
    room = best(options).move["room"]
    if not style.access or p in (style.solo, style.skip_access) or room not in COMMON:
        return {}
    if len(s.doors.get(room, [])) != s.capacity - 1 or s.turn % 4 == 3:
        return {}
    q, limit = proposed(s, room, style, h)
    if not q:
        return {}
    # Never promise to take more off a bill than a roughly equal share.
    limit = min(limit, s.rent // 4 + min(0, terms(h.deals, p)))
    if limit <= 0:
        return {}
    floor, ask = quote(s, options, q, h)
    offer = max(1, (limit + 1) // 2)
    bluff = (
        style.bluff
        and q != style.honest
        and offer < limit
        and q not in h.exposed
        and s.points[q] <= s.points[p] + 1
    )
    believe = bluff and q not in h.bids_short and s.points[q] < 14
    accept_now = offer >= floor and (believe or offer >= ask)
    counter = 0 if accept_now else max(offer + 1, ask)
    price = (counter or offer) if counter <= limit else 0
    called = bluff and not accept_now
    if called and price > offer:
        h.exposed.add(q)
    row = dict(
        month=s.month,
        turn=s.turn,
        room=room,
        seller=p,
        buyer=q,
        offer=offer,
        counter=counter,
        price=price,
        bluff=bluff,
        called=called,
        limit=limit,
        floor=floor,
        accepted=bool(price),
        used=False,
        attempted=False,
    )
    if price:
        h.deals.append(row)
    return row


def observe(h: History, s: Home, c: Choice) -> None:
    """Others can still take the place before the buyer acts."""
    for d in h.deals:
        if d["buyer"] == s.active and d["turn"] // 4 == s.turn // 4:
            d["attempted"] = True
            d["used"] = c.move["room"] == d["room"]


def decision(s: Home, style: Profile, h: History) -> tuple[Choice, Data]:
    personal = style.confined and s.active == style.solo
    options = choices(
        s,
        False if personal else style.shared,
        confined=personal,
        commitment=terms(h.deals, s.active),
    )
    offer = bargain(s, options, style, h)
    c = outside(options, offer["room"]) if offer.get("accepted") else best(options)
    observe(h, s, c)
    return c, offer


def propose(s: Home, h: History) -> tuple[dict[str, int], dict[str, int]]:
    """Accommodate promises in agreement order and disclose anything infeasible."""
    j = (s.month - 1) % 4
    initial = propose_even_total(list(SEATS[j:] + SEATS[:j]), s.cash, s.rent, [])
    plan = initial.copy()
    for deal in h.deals:
        p, q = deal["seller"], deal["buyer"]
        cover = min(deal["price"], plan[p], s.cash[q] - plan[q])
        deal["planned"] = cover
        plan[p] -= cover
        plan[q] += cover
    return initial, plan


def secret(s: Home, p: str, plan: dict[str, int], style: Profile, h: History) -> int:
    """A trailing bot may deny a win, or keep money promised to a stronger rival."""
    n = plan[p]
    leader = max(s.points.values())
    safe = s.month < 12 and s.strikes < 2 and sum(s.cash.values()) >= s.rent
    if style.bluff and p != style.honest and safe and n and s.points[p] < leader:
        if leader >= 16:
            return 0
        pledged = sum(
            d["planned"]
            for d in h.deals
            if d["buyer"] == p and s.points[d["seller"]] > s.points[p]
        )
        if not s.strikes and pledged and s.cash[p] - n < 3:
            return n - min(pledged, n)
    # Voluntary insurance against publicly observed short bids.
    risk = sum(v for q, v in h.bids_short.items() if p != q)
    if s.strikes or s.month == 12 or s.points[p] >= 16:
        return min(s.cash[p], n + risk)
    return n


def reveal(h: History, plan: dict[str, int], bids: dict[str, int]) -> None:
    """Only the public bid below an affordable plan counts against reliability."""
    short = {p: plan[p] - n for p, n in bids.items() if plan[p] > n}
    h.bids_short = short.copy()
    # Allocate any deliberate short bid to the most recent cover promise first.
    for d in reversed(h.deals):
        p, q = d["seller"], d["buyer"]
        missing = min(short.get(q, 0), d["planned"])
        d["reneged"] = missing
        if missing:
            short[q] -= missing
            h.distrust[p, q] = h.distrust.get((p, q), 0) + 1


def rent(s: Home, style: Profile, h: History) -> Data:
    initial, plan = propose(s, h)
    bids = {p: secret(s, p, plan, style, h) for p in SEATS}
    reveal(h, plan, bids)
    return dict(initial=initial, promises=plan, bids=bids)
