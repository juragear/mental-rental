"""Versioned four-seat tuning experiment over the existing Combo deck."""

from copy import deepcopy
from dataclasses import replace
from .combos import combos
from .model import Rules, SCENARIO, Data, integer, read


def balanced() -> Rules:
    return tune(read(SCENARIO.with_name("balance.json")))


def validate(cfg: Data) -> None:
    for field in (
        "selective",
        "patient",
        "focus",
        "forecast",
        "outlook",
        "budget",
        "judgement",
    ):
        if type(cfg.get(field, False)) is not bool:
            raise ValueError(f"Invalid policy setting {field}")
    loss = cfg.get("job_loss", 0.30)
    if type(loss) not in (float, int) or not 0 <= loss <= 1:
        raise ValueError("Invalid job weight")
    if "hand" in cfg and (type(cfg["hand"]) is not list or len(cfg["hand"]) != 2):
        raise ValueError("Set opening counts for both decks")
    for name, ids in (("fund", {"O18", "O36"}), ("contracts", {"O08", "O21", "O39"})):
        if name in cfg and set(cfg[name]) != ids:
            raise ValueError(f"Missing or unknown {name} cards")


def tune(cfg: Data) -> Rules:
    cfg = deepcopy(cfg)
    validate(cfg)
    r = combos(integer(cfg.get("wage", 6), 1))
    r.config.update(
        victory_target=integer(cfg["target"], 1), starting_cash=integer(cfg["start"])
    )
    if "hand" in cfg:
        r.config["starting_furnishings"] = integer(cfg["hand"][0], 1)
        r.config["starting_opportunities"] = integer(cfg["hand"][1], 1)
        for d in ("furnishings", "opportunities"):
            if r.config["starting_" + d] * r.config["player_count"] > sum(
                c.deck == d for c in r.cards.values()
            ):
                raise ValueError("Too few cards for opening deal")
    s = r.scenario
    s.update(balance=cfg, id=cfg["id"])
    s["jobs"]["wage"] = r.config["work_wage"]
    s["combo"].update(reserve=[], mode="shuffle")
    rent = integer(cfg["rent"], 1)
    if rent % r.config["player_count"]:
        raise ValueError("Rent needs whole shares")
    s["household"]["rent"] = rent
    pay = integer(cfg["shift"], 1)
    if pay <= r.config["work_wage"]:
        raise ValueError("Shared work must pay a premium")
    s["elegant"]["shared_shift"] = pay
    for shift in s["jobs"]["shifts"].values():
        shift["pay"] = pay
    if set(cfg["goals"]) != {c.id for c in r.cards.values() if c.goal}:
        raise ValueError("Expected all and only the Opportunity goals")
    for k, c in r.cards.items():
        if c.goal:
            effect = c.effect.copy()
            if "fund" in cfg and effect.get("recipient") == "selected_others":
                effect.update(
                    recipient="selected_players",
                    amount_each=integer(cfg["fund"][c.id], 1),
                )
            if c.temporary and "boost" in cfg:
                effect["amount"] = integer(cfg["boost"], 1)
            if effect["op"] == "contract" and "contracts" in cfg:
                amount = integer(cfg["contracts"][c.id], 1)
                effect["amount"] = amount
                s["jobs"]["contracts"][c.id]["pay"] = amount
            r.cards[k] = replace(c, effect=effect, vp=integer(cfg["goals"][c.id], 1))
        elif c.category == "Amenity":
            r.cards[k] = replace(c, vp=integer(cfg["utility"], 1))
    s["elegant"]["amenity_points"] = cfg["utility"]
    if cfg["selective"]:
        s["planner"]["version"] = "public-demand-v1"
    return r
