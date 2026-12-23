"""Card-market decisions from public scores and purchasing power."""

from dataclasses import dataclass

from .engine import bonus, eligible, score
from .model import Data, Rules, State


@dataclass(frozen=True)
class Outlook:
    points: dict[str, int]
    actions: dict[str, int]
    discount: int
    bankable: int


def outlook(r: Rules, s: State, p: str) -> Outlook:
    ready = (
        r.cards[k].vp
        for k in s.players[p].hand
        if r.cards[k].goal and eligible(r, s, p, k)
    )
    return Outlook(
        {q: score(r, s, q) for q in s.order},
        s.actions.copy(),
        bonus(r, s, "discount"),
        max(ready, default=0) if s.month == r.config["lease_months"] else 0,
    )


def bid_limit(r: Rules, info: Outlook, q: str, k: str, months: int, spare: int) -> int:
    """Reserve installation costs if there is no later shift to pay for them."""
    c = r.cards[k]
    if c.goal or months > 1:
        return spare
    if not info.actions[q]:
        return 0
    wage = (info.actions[q] - 1) * r.config["work_wage"]
    return min(spare, spare + wage - max(0, c.price - info.discount))


def price_target(
    r: Rules,
    info: Outlook,
    p: str,
    q: str,
    k: str,
    months: int,
    spare: int,
    floor: int,
    ready: bool,
) -> int:
    c = r.cards[k]
    if floor > bid_limit(r, info, q, k, months, spare):
        return 0
    if c.goal and not ready:
        return floor
    finish = info.points[q] + c.vp
    leader = max(info.points.values())
    if months == 1 and finish >= max(leader, info.points[p] + info.bankable):
        return 0
    return floor


def acquisition(
    r: Rules, info: Outlook, p: str, k: str, months: int, spare: int, parts: Data
) -> Data:
    """The last scoring slot is worth only the improvement over an existing goal."""
    c = r.cards[k]
    if c.rooms and info.actions[p] == 1 and spare < max(0, c.price - info.discount):
        if months == 1:
            return {"cannot fund installation and rent": 0}
        # I would have to spend this turn working or wait until next month.
        return {**parts, "delayed installation": -r.scenario["negotiation"]["dollar"]}
    if months > 1 or not c.goal or c.effect["op"] == "contract":
        return parts
    cfg = r.scenario["negotiation"]
    replacement = max(0, parts["future goal"] - info.bankable * cfg["vp"])
    if c.goal.get("min_cash", 0) > spare + info.actions[p] * r.config["work_wage"]:
        replacement = 0
    return {"better final goal": replacement, "effect premium": parts["effect premium"]}
