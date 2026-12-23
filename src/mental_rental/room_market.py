"""A pricing sensitivity check against the frozen, printed-VP market bots."""

from .ownership_trial import SPACE_PROBES
from .model import Rules, State, Data
from .finished_rooms import Design, Board, board
from .territory import slots
from .negotiation import stage
from .bargaining import sale, speakers
from .engine import owned
from .card_trial import thematic, potential

# Isolated policy probes for the v2 65-card deck. Never enabled in normal play.
PROBES = (
    "seller_stock",
    "seller_distress",
    "next_seller",
    "rotate_buyer",
    *SPACE_PROBES,
)


def fit(r: Rules, s: State, d: Design, b: Board, p: str, k: str) -> int:
    """Public fit of one offered item, in dollars. No private cards."""
    c = r.cards[k]
    best = 0
    for t in c.rooms:
        tile = r.rooms[t]
        counts = slots(r, s, t)
        free = tile.slots - sum(counts.values())
        if tile.beds and s.players[p].room != t:
            continue
        if c.slots > free and (
            tile.beds or t not in b.full or b.leaders.get(t, p) == p
        ):
            continue
        points = d.bedroom(tile.slots) if tile.beds else d.share * int(p not in counts)
        gain = points * (2 if free == c.slots else 1)
        income = d.amenity if c.category == "Amenity" else d.decor
        if thematic(r):
            income = potential(r, s, p, k, t, free)
        best = max(
            best, gain + income - c.price + 1 - int(c.slots > free) * d.challenge
        )
    return best


def personal(
    r: Rules, s: State, d: Design, b: Board, p: str, k: str, *, selling: bool = False
) -> int:
    """Each participant appraises the same card against their own objectives."""
    c = r.cards[k]
    hand = s.players[p].hand
    matches = 0
    for i in hand:
        g = r.cards[i].goal
        if g.get("room") in c.rooms and g.get("type", c.category) == c.category:
            matches += 1
        if g.get("slots_each") == c.slots or (
            "installed_amenities" in g and c.category == "Amenity"
        ):
            matches += 1
    stock = sum(bool(r.cards[i].rooms) and i != k for i in hand)
    if selling and r.scenario.get("market_probe") == "seller_stock":
        stock = 0
    need = (
        fit(r, s, d, b, p, k)
        + 2 * matches
        - min(stock, 3)
        - int(len(owned(s, p)) >= d.tokens)
    )
    return max(0, need)


def worth_retrying(s: State, p: str, k: str, q: str, floor: int, demand: int) -> bool:
    buyer = s.players[q]
    budget = buyer.cash - (buyer.rent if not s.actions[q] else 0)
    if budget < floor:
        return False
    past = s.memory.get("rejected", {}).get(f"{p}/{k}/{q}")
    if past is None:
        return True
    old, fit_at_time, prior_budget = past
    return bool(floor < old or demand > fit_at_time or prior_budget < old <= budget)


def scarce(r: Rules, s: State, p: str, k: str) -> bool:
    c = r.cards[k]
    alternatives = sum(
        i != k and bool(set(r.cards[i].rooms) & set(c.rooms)) for i in s.players[p].hand
    )
    return not alternatives and (c.category == "Amenity" or c.slots == 1)


def offer(
    r: Rules, s: State, d: Design, b: Board, p: str
) -> tuple[str, str, int, int] | None:
    cfg = r.scenario["planner"]
    me = s.players[p]
    options = []
    for k in sorted(me.hand):
        if not r.cards[k].rooms:
            continue
        reserve = personal(r, s, d, b, p, k, selling=True)
        for q in cfg["furniture_partners"][p]:
            if p == q or not s.players[q].cash:
                continue
            demand = fit(r, s, d, b, q, k)
            if not demand:
                continue
            risk = int(b.points[q] > b.points[p]) + int(b.points[q] >= d.target - 2)
            discount = (
                me.cash < me.rent
                and r.scenario.get("market_probe") != "seller_distress"
            )
            floor = max(1, reserve + 1 + risk - int(discount))
            if r.scenario.get("scarce") and scarce(r, s, p, k):
                floor += 1
            if r.scenario.get("recall") and not worth_retrying(
                s, p, k, q, floor, demand
            ):
                continue
            if floor > demand + 1:
                continue
            ask = max(floor, (floor + demand + 1) // 2)
            options.append((demand - floor, k, q, ask, floor))
    if not options:
        return None
    if r.scenario.get("market_probe") == "rotate_buyer":
        order = speakers(r, s)
        _, k, q, ask, floor = max(
            options, key=lambda a: (a[0], a[1], -order.index(a[2]))
        )
    else:
        _, k, q, ask, floor = max(options)
    return k, q, ask, floor


def bargain(r: Rules, s: State, d: Design, rows: list[Data]) -> State:
    b = board(r, s, d)
    for p in speakers(r, s):
        choice = offer(r, s, d, b, p)
        if not choice:
            continue
        k, q, ask, floor = choice
        me = s.players[q]
        budget = max(0, me.cash - (me.rent if not s.actions[q] else 0))
        limit = min(budget, personal(r, s, d, b, q, k) - int(b.points[p] > b.points[q]))
        bid = min(ask, max(0, limit))
        accepted = bid >= floor
        for kind, amount in [
            ("OFFER_CREATED", ask),
            ("TRADE_COMMITTED" if accepted else "OFFER_REJECTED", bid),
        ]:
            rows.append(
                dict(
                    type=kind,
                    offer=dict(
                        terms=[dict(source=p, target=q, value=k), dict(value=amount)]
                    ),
                )
            )
        if accepted:
            return stage(r, s, sale(p, q, k, bid))[0]
        if r.scenario.get("recall"):
            s.memory.setdefault("rejected", {})[f"{p}/{k}/{q}"] = (
                floor,
                fit(r, s, d, b, q, k),
                budget,
            )
        if r.scenario.get("market_probe") != "next_seller":
            break
    return s
