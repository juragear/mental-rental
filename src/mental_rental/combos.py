"""Optional action costs over Elegant. Preserve the opening deal for matched trials."""

from collections import Counter
from copy import deepcopy
from .elegant import elegant
from .model import Rules, SCENARIO, integer, read


def combos(wage: int | None = None, *, open_trading: bool = True) -> Rules:
    r = configure(elegant(wage))
    if open_trading:
        r.scenario["open_trading"] = "any-seat-v1"
    return r


def configure(base: Rules, mode: str = "split") -> Rules:
    if mode not in ("split", "control", "eight", "shuffle", "paid_bike"):
        raise ValueError("Unknown cost experiment")
    if "elegant" not in base.scenario or "combo" in base.scenario:
        raise ValueError("Expected an Elegant fixture")
    r = deepcopy(base)
    cfg = read(SCENARIO.with_name("combos.json"))
    costs = cfg["costs"]
    if set(costs) != {c.id for c in r.cards.values() if c.goal}:
        raise ValueError("Missing or unknown Opportunity")
    for k in cfg["extra"]:
        code = k.split("#")[0]
        if k != code + "#2" or k in r.cards or code not in costs:
            raise ValueError("Invalid duplicate Opportunity")
        r.cards[k] = r.cards[code + "#1"]
    if Counter(integer(costs[c.id]) for c in r.cards.values() if c.goal) != {
        0: 4,
        1: 4,
        2: 2,
    }:
        raise ValueError("Expected four free, four single and two double cards")
    if mode == "eight":
        for k in cfg["extra"]:
            del r.cards[k]
    if mode == "paid_bike":
        costs["O08"] = 1
    run = r.scenario
    run["id"] = cfg["id"]
    run["combo"] = dict(
        mode=mode, reserve=[] if mode in ("shuffle", "eight") else cfg["extra"]
    )
    if mode != "control":
        run["household"]["event_tokens"] = costs
    return r
