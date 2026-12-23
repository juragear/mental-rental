"""Public placement estimates for the seller. No rival preferences or inventory."""

from dataclasses import dataclass, replace
from math import ceil

from .engine import bonus
from .model import Rules, State
from .territory import shift_bonus, slots

VERSION = "surplus-v1"


def upgrade_pricing(r: Rules) -> Rules:
    """Version the price policy without changing the physical variant or seat weights."""
    cfg = r.scenario.get("planner", {})
    if not cfg.get("profiles") or cfg.get("furniture_pricing", VERSION) != VERSION:
        raise ValueError("Expected strategy profiles with a supported pricing policy")
    planner = dict(cfg, furniture_pricing=VERSION)
    return replace(r, scenario=dict(r.scenario, planner=planner))


def enabled(r: Rules) -> bool:
    version = r.scenario.get("planner", {}).get("furniture_pricing")
    if version is not None and version != VERSION:
        raise ValueError("Unknown furniture pricing policy")
    return version == VERSION


def liquidity(r: Rules, spare: int) -> float:
    """Reuse the original market's marginal utility for surplus cash."""
    return 1 - 0.55 * min(1, max(0, spare) / max(1, r.config["work_wage"]))


def split_surplus(cost: float, value: float, budget: int, adjustment: int = 0) -> int:
    """Split the estimated gains only if an affordable whole-dollar deal exists."""
    limit = min(budget, int(value))
    if limit < 1 or cost > limit:
        return 0
    middle = ceil((cost + value) / 2) + adjustment
    return min(limit, max(1, ceil(cost), middle))


@dataclass(frozen=True)
class Use:
    room: str
    setup: int
    extra_income: int
    ceiling: int
    value: float
    work: int


@dataclass(frozen=True)
class Public:
    """Just the public information needed to assess unopposed placements."""

    stock: dict[str, dict[str, int]]
    space: dict[str, int]
    residents: dict[str, set[str]]
    premiums: dict[str, int]
    spent: tuple[str, ...]
    discount: int
    wage: int
    spare: dict[str, int]


def observe(r: Rules, s: State, space: dict[str, int]) -> Public:
    shared = r.scenario["jobs"]["shifts"]
    return Public(
        {t: dict(slots(r, s, t)) for t in shared},
        space,
        {t: {q for q, v in s.players.items() if v.room == t} for t in r.rooms},
        {t: shift_bonus(r, s, t) for t in shared},
        tuple(s.spent_keys),
        bonus(r, s, "discount"),
        r.config["work_wage"] + bonus(r, s, "work_bonus"),
        {p: v.cash - v.rent for p, v in s.players.items()},
    )


def premium(r: Rules, board: Public, q: str, t: str, size: int, refresh: bool) -> int:
    """Incremental earnings from one use over the best room already controlled."""
    if t not in board.stock or (not refresh and t in board.spent):
        return 0
    before = 0
    for room, amounts in board.stock.items():
        if not refresh and room in board.spent:
            continue
        other = max((n for p, n in amounts.items() if p != q), default=0)
        if amounts.get(q, 0) > other:
            before = max(before, board.premiums[room])
    counts = board.stock[t]
    if counts.get(q, 0) + size <= max(
        (n for p, n in counts.items() if p != q), default=0
    ):
        return 0
    added = size if r.scenario["table"].get("room_income") else 0
    return max(0, board.premiums[t] + added - before)


def forecast(
    r: Rules, b: Public, q: str, k: str, left: int, months: int, price: int
) -> Use | None:
    """Evaluate a specific payment, including shifts required before a placement."""
    c = r.cards[k]
    spare = b.spare[q]
    if spare < price:
        return None
    now = max(0, c.price - b.discount)
    work = ceil(max(0, now + price - spare) / max(1, b.wage))
    delayed = work >= left
    if delayed and months == 1:
        return None
    cost = c.price if delayed else now
    if delayed:
        wage = r.config["work_wage"]
        # Reserve today's rent first. A later work action can fund the installation.
        carry = spare - price + left * b.wage
        work = left + ceil(max(0, cost - carry) / max(1, wage))
        if work >= left + (months - 1) * r.config["rounds_per_month"]:
            return None
    ceiling = (
        min(spare, spare + max(0, left - 1) * b.wage - now) if months == 1 else spare
    )
    earnings = []
    for t in sorted(c.rooms):
        if b.space[t] < c.slots or b.residents[t] - {q}:
            continue
        gain = 0
        future = (months - 1) * r.config["rounds_per_month"]
        if left + future > work + 1:
            gain = premium(
                r,
                b,
                q,
                t,
                c.slots,
                delayed or left <= work + 1 or t in b.spent and months > 1,
            )
        earnings.append((gain, t))
    if not earnings:
        return None
    extra, room = max(earnings)
    cfg = r.scenario["negotiation"]
    # Anonymous buyer with the v1 market's installation and action costs.
    item = (
        c.vp * cfg["vp"]
        - round(0.55 * cfg["vp"])
        - round(cost * cfg["dollar"] / 2 + c.slots * cfg["slot"])
    )
    value = item / (cfg["dollar"] * liquidity(r, spare)) + extra
    return Use(room, cost, extra, ceiling, value, work)
