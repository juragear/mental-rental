"""Opportunity pricing for two alternative saver policies on v4."""

from dataclasses import dataclass, replace

from .engine import control, eligible, score
from .model import Data, Rules, State
from .social import adaptive
from .profiles import weights

WITHHOLD = "withhold"
SPECULATE = "speculate"


def strategies(r: Rules, seats: dict[str, str], *, patient: bool = False) -> Rules:
    """Reuse the saver scoring policy and layer in the selected market strategy."""
    if not seats or r.scenario.get("table", {}).get("edition") != 4:
        raise ValueError("Choose adaptive v4 seats")
    tactics = dict(r.scenario.get("tactics", {}))
    active = {}
    for p, name in seats.items():
        if (
            weights(r, p)
            or not adaptive(r, p)
            or name not in ("passive", WITHHOLD, SPECULATE)
        ):
            raise ValueError(f"Invalid saver assignment {p} {name}")
        tactics[p] = "bank"
        if name != "passive":
            active[p] = name
    cfg = dict(r.scenario["planner"])
    if active:
        version = "patient-v1" if patient else "opportunity-v1"
        cfg["opportunity_market"] = dict(version=version, seats=active)
    else:
        cfg.pop("opportunity_market", None)
    return replace(r, scenario=dict(r.scenario, tactics=tactics, planner=cfg))


def style(r: Rules, p: str) -> str:
    cfg = r.scenario.get("planner", {}).get("opportunity_market", {})
    return str(cfg.get("seats", {}).get(p, ""))


def patient_sale(r: Rules) -> bool:
    cfg = r.scenario.get("planner", {}).get("opportunity_market", {})
    return bool(cfg.get("version") == "patient-v1")


@dataclass(frozen=True)
class Market:
    policy: str
    asks: dict[tuple[str, str], int]
    reserves: dict[str, int]
    buyers: dict[str, dict[str, int]]


def ceiling(r: Rules, s: State, p: str, q: str, k: str, ready: bool) -> int:
    """Estimate a buyer's maximum in cash from public conditions on the board."""
    card = r.cards[k]
    cfg = r.scenario["negotiation"]
    wallet = s.players[q]
    spare = wallet.cash - wallet.rent
    if spare <= 0:
        return 0
    points = score(r, s, q)
    target = r.config["victory_target"]
    last = s.month == r.config["lease_months"]
    if last and not s.active:
        return 0
    if ready and (
        points + card.vp >= target or (last and points + card.vp >= score(r, s, p))
    ):
        return 0
    budget = min(spare, cfg["max_price"])
    goal = (card.vp * cfg["vp"] - cfg["threshold"]) // cfg["dollar"] if ready else 0
    goal = min(goal, spare - card.goal.get("min_cash", 0))
    room = card.effect.get("room")
    job = (
        room
        and control(r, s, room) == q
        and (not last or s.actions[q] and room not in s.spent_keys)
    )
    return int(min(budget, max(0, goal, cfg["max_price"] if job else 0)))


def reserve(r: Rules, s: State, p: str, k: str, own_ready: bool, kind: str) -> int:
    """Protect VP I can score. Otherwise compare a sale with waiting another month."""
    c = r.cards[k]
    me = s.players[p]
    urgent = me.cash < me.rent and not s.actions[p]
    last = s.month == r.config["lease_months"]
    need = 1 if urgent or last else c.vp
    if own_ready:
        spare_goal = any(
            j != k
            and r.cards[j].goal
            and r.cards[j].vp >= c.vp
            and eligible(r, s, p, j)
            for j in me.hand
        )
        if kind != SPECULATE or not (spare_goal or urgent):
            return 0
        need = c.vp
    paid = s.memory.get("purchases", {}).get(p, {}).get(k, 0)
    if patient_sale(r):
        # Only cash out when the money could cover rent or fund a furnishing.
        unspent = me.cash - me.rent
        if (
            unspent >= 0
            and not any(
                r.cards[j].rooms and r.cards[j].price > unspent for j in me.hand
            )
            and not (kind == SPECULATE and paid)
        ):
            return 0
        need = max(need, paid)
    if kind == SPECULATE:
        need = max(need, paid + 1)
    return int(need)


def draw_premium(r: Rules, s: State, p: str) -> float:
    """Price a blind draw from market depth, never the identity of the next card."""
    if style(r, p) != SPECULATE or not r.scenario["negotiation"]["attempts"]:
        return 0.0
    if s.month == r.config["lease_months"] and s.actions[p] <= 1:
        return 0.0
    buyers = sum(
        q != p
        and v.cash >= v.rent + 2
        and score(r, s, q) + 2 < r.config["victory_target"]
        for q, v in s.players.items()
    )
    stock = sum(bool(r.cards[k].goal) for k in s.players[p].hand)
    return 0.30 * buyers / (1 + stock)


def counter_for_margin(m: Market | None, k: str, seller: str, price: int) -> bool:
    if not m or m.policy != SPECULATE:
        return False
    return any(q != seller and bid >= price for q, bid in m.buyers.get(k, {}).items())


def market(r: Rules, s: State, p: str) -> Market | None:
    kind = style(r, p)
    if not kind:
        return None
    asks: dict[tuple[str, str], int] = {}
    reserves: dict[str, int] = {}
    buyers: dict[str, dict[str, int]] = {}
    held = s.players[p].hand
    # Only public card definitions are priced for hypothetical purchases.
    for k, c in r.cards.items():
        if not c.goal or (k not in held and kind != SPECULATE):
            continue
        bids = {}
        for q in s.order:
            if q != p:
                amount = ceiling(r, s, p, q, k, eligible(r, s, q, k))
                if amount:
                    bids[q] = amount
        buyers[k] = bids
        if k not in held:
            continue
        floor = reserve(r, s, p, k, eligible(r, s, p, k), kind)
        if floor:
            reserves[k] = floor
            for q, price in bids.items():
                if price >= floor:
                    asks[q, k] = price
    return Market(kind, asks, reserves, buyers)


def appraisal(
    r: Rules, market: Market, k: str, seller: str, selling: bool, parts: Data
) -> Data:
    cfg = r.scenario["negotiation"]
    if selling and k in market.reserves:
        reserve = market.reserves[k]
        return {"minimum sale value": reserve * cfg["dollar"] - cfg["threshold"]}
    if not selling and market.policy == SPECULATE:
        # Don't plan to flip the card straight back to its seller. Keep a margin.
        buyers = market.buyers.get(k, {})
        bid = max((price for q, price in buyers.items() if q != seller), default=0)
        resale = (bid - 1) * cfg["dollar"] + cfg["threshold"]
        if resale > sum(parts.values()):
            return {**parts, "resale premium": resale - sum(parts.values())}
    return parts


def purchase(r: Rules, s: State, offer: Data) -> None:
    item, cash = offer["terms"]
    k = item["value"]
    if not r.cards[k].goal:
        return
    a, b = item["source"], item["target"]
    s.memory.get("purchases", {}).get(a, {}).pop(k, None)
    if (
        weights(r, b)
        or style(r, b) == SPECULATE
        or (patient_sale(r) and style(r, b) == WITHHOLD)
    ):
        s.memory.setdefault("purchases", {}).setdefault(b, {})[k] = cash["value"]
