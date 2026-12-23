"""Planner v1. Public reputation and pair-specific trading history."""

from dataclasses import replace
from .model import Rules, State, Data


def planners(r: Rules, seats: list[str] | None = None) -> Rules:
    selected = r.scenario["seats"] if seats is None else seats
    if "powers" not in r.scenario or not set(selected) <= set(r.scenario["seats"]):
        raise ValueError("Expected house powers seats")
    policy = dict(version="planner-v1", seats=list(selected), depth=3, width=3)
    return replace(r, scenario=dict(r.scenario, planner=policy))


def smart(r: Rules, p: str) -> bool:
    return p in r.scenario.get("planner", {}).get("seats", [])


def upgrade(r: Rules, seats: list[str] | None = None) -> Rules:
    """Select adaptive planners without modifying the rules or existing presets."""
    if r.scenario.get("table", {}).get("edition") != 4:
        raise ValueError("Adaptive planners require tabletop v4")
    cfg = r.scenario["planner"]
    selected = list(cfg["seats"] if seats is None else seats)
    if len(set(selected)) != len(selected) or not set(selected) <= set(cfg["seats"]):
        raise ValueError("Select distinct planning seats")
    policy = dict(cfg, version="planner-v2", adaptive=sorted(selected))
    return replace(r, scenario=dict(r.scenario, planner=policy))


def adaptive(r: Rules, p: str) -> bool:
    return p in r.scenario.get("planner", {}).get("adaptive", ())


def payment_record(s: State, ledger: dict[str, Data], broken: tuple[str, ...]) -> None:
    """Public outcomes only. Neither pledges nor other private choices are inputs."""
    record = s.memory.setdefault("record", {})
    for p, row in ledger.items():
        tally = record.setdefault(p, [0, 0, 0])
        tally[0] += row["paid"] > s.players[p].rent
        tally[1] += p in broken
        tally[2] += row["paid"] < s.players[p].rent


def persona(r: Rules, p: str) -> str:
    return str(r.scenario.get("agents", {}).get(p, "cooperative"))


def trust(s: State, p: str, q: str) -> int:
    pair = s.memory.get("ties", {}).get(p + q, 0)
    return int(pair) - (3 if q in s.distrust else 0)


def favour(s: State, p: str, q: str, amount: int) -> None:
    if p == q:
        return
    ties = s.memory.setdefault("ties", {})
    ties[p + q] = max(-3, min(3, ties.get(p + q, 0) + amount))


def trade_history(s: State, kind: str, offer: Data) -> None:
    item, cash = offer["terms"]
    a, b, k = item["source"], item["target"], item["value"]
    market = s.memory.setdefault("market", {})
    if kind == "OFFER_CREATED":
        market[a + b + k] = [s.month, cash["value"]]
    if kind == "TRADE_COMMITTED":
        market[b + a + k] = [s.month, 1]
        for x, y in ((a, b), (b, a)):
            favour(s, x, y, 1)


def rent_history(s: State, ledger: dict[str, Data], broken: tuple[str, ...]) -> None:
    for p, row in ledger.items():
        if row["paid"] < s.players[p].rent:
            for q, other in ledger.items():
                if other["paid"] > s.players[q].rent:
                    favour(s, p, q, 1)
                if q in broken:
                    favour(s, p, q, -2)
    market = s.memory.get("market", {})
    s.memory["market"] = {k: v for k, v in market.items() if v[0] >= s.month - 1}


def help_token(
    r: Rules, s: State, p: str, q: str, targets: tuple[str, ...], card: str = ""
) -> bool:
    if r.scenario.get("no_deal_seat") in (p, q):
        return False
    if not smart(r, q):
        return (
            persona(r, q) not in ("solo", "leech", "hoarder", "random")
            and p not in s.distrust
            and (
                s.actions[q] > 1
                or q in targets
                and s.players[q].cash >= s.players[q].rent
            )
        )
    v = s.players[q]
    if persona(r, q) in ("solo", "leech") or p in s.distrust or trust(s, q, p) < 0:
        return False
    if s.month == r.config["lease_months"] and s.actions[q] == 1:
        return False
    if q in targets:
        amount = r.cards[card].effect.get("amount_each", 2) if card else 2
        return v.cash + amount >= v.rent or s.actions[q] > 1
    return s.actions[q] > 1 and trust(s, q, p) > 0 and v.cash < v.rent
