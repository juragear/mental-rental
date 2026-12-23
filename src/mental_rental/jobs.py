"""Optional room jobs layered over the unchanged House Powers edition."""

from dataclasses import replace
from .model import SCENARIO, Data, Rules, integer, load_rules, read
from .social import planners


def jobs(
    wage: int | None = None, contracts: bool = True, *, pricing: bool = True
) -> Rules:
    cfg = read(SCENARIO.with_name("jobs.json"))
    if not contracts:
        cfg["contracts"] = {}
    base = load_rules(
        scenario=SCENARIO.with_name("powers.json"),
        wage=cfg["wage"] if wage is None else wage,
    )
    rules = configure(planners(base), cfg)
    if pricing and contracts:
        rules.scenario["pricing"] = "contract-pricing-v2"
    return rules


def configure(base: Rules, cfg: Data) -> Rules:
    from copy import deepcopy

    r = deepcopy(base)
    if set(cfg["shifts"]) != {"R05", "R06", "R08", "R09"}:
        raise ValueError("Expected four communal jobs")
    integer(cfg["max_fee"], 1)
    for room, job in cfg["shifts"].items():
        deck = job["draw"]
        if deck not in ("", "opportunities", "furnishings"):
            raise ValueError("Unsupported work draw")
        text = f"Work for ${integer(job['pay'], 1)}"
        if deck:
            text += " and draw from " + deck + " if available"
        r.scenario["powers"]["rooms"][room] = dict(name=job["name"], text=text + ".")
        r.scenario["territory"]["keys"][room] = "Work"
    for code, offer in cfg["contracts"].items():
        if code not in ("O08", "O21", "O39") or offer["room"] not in cfg["shifts"]:
            raise ValueError("Unsupported contract")
        k = code + "#1"
        effect = dict(
            op="contract", room=offer["room"], amount=integer(offer["pay"], 1)
        )
        r.cards[k] = replace(r.cards[k], name=offer["name"], effect=effect)
    r.scenario.update(id=cfg["id"], jobs=cfg)
    return r


def contract(r: Rules, kind: str, card: str) -> str:
    if kind == "Event" and r.cards[card].effect["op"] == "contract":
        return str(r.cards[card].effect["room"])
    return ""


def tactic(r: Rules, p: str) -> str:
    return str(r.scenario.get("tactics", {}).get(p, ""))
