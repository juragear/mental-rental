"""Tabletop trial. Preserve the original balance build for paired playtests."""

from copy import deepcopy
from dataclasses import replace

from .balance import tune
from .model import SCENARIO, Data, Rules, read, integer


# Printed goal subtitles. These are presentation copy and never define effect identity.
GOAL_TITLES = {
    "O04": "Laundry boss",
    "O07": "Lounge makeover",
    "O08": "New bathroom",
    "O18": "Shared taps",
    "O21": "Kitchen crew",
    "O36": "Party venue",
    "O39": "Small loads",
    "O50": "Smart shopper",
}


def table(*, haggle: bool = False) -> Rules:
    config = read(SCENARIO.with_name("table.json"))
    if haggle:
        config["haggle"] = True
    return trial(config)


def house() -> Rules:
    """Use the v2 deck and theme with the third tabletop experiment."""
    return furnish(read(SCENARIO.with_name("house.json")))


def flatmates() -> Rules:
    """Overlay the fourth playtest on the same physical deck, layout and opening."""
    base = read(SCENARIO.with_name("house.json"))
    cfg = read(SCENARIO.with_name("flatmates.json"))
    changes = {**base["changes"], **cfg["changes"]}
    return furnish({**base, **cfg, "changes": changes})


def configure_payouts(r: Rules, cfg: Data) -> None:
    if cfg.get("open_rescue"):
        r.scenario["secret"]["cap"] = r.scenario["household"]["rent"]
    if cfg.get("room_income"):
        jobs = r.scenario["jobs"]
        jobs["max_fee"] = max(
            r.config["work_wage"]
            + max(x.slots for x in r.rooms.values())
            + r.cards["O04#1"].effect["amount"],
            *(job["pay"] for job in jobs["contracts"].values()),
        )


def furnish(settings: Data) -> Rules:
    base = read(SCENARIO.with_name("table.json"))
    changes = {**base["changes"], **settings["changes"]}
    return trial({**base, **settings, "changes": changes})


def validate(r: Rules, config: Data) -> None:
    if not isinstance(config.get("id"), str) or not config["id"].strip():
        raise ValueError("Expected a named table experiment")
    for key in (
        "appraise",
        "flat",
        "premium",
        "haggle",
        "selfish",
        "secondhand",
        "rent_hand",
        "once",
        "challenge_key",
        "room_income",
        "open_rescue",
        "ask_first",
    ):
        if type(config.get(key, False)) is not bool:
            raise ValueError(f"Invalid table switch {key}")
    if "amenity" in config:
        integer(config["amenity"], 1)
    if set(config["shifts"]) != set(r.scenario["jobs"]["shifts"]):
        raise ValueError("Expected all five shared shifts")
    if set(config["names"]) - {c.id for c in r.cards.values()}:
        raise ValueError("Unknown card in table theme")
    for text in (*config["names"].values(), *config["shifts"].values()):
        if not isinstance(text, str) or not text.strip():
            raise ValueError("Missing name in table theme")


def trial(config: Data) -> Rules:
    config = deepcopy(config)
    cfg = {**read(SCENARIO.with_name("balance.json")), **config["changes"]}
    r = tune(cfg)
    validate(r, config)
    r.scenario.update(id=config["id"], table=config)
    if "shared_slots" in config:
        slots = integer(config["shared_slots"], 2)
        for key, room in r.rooms.items():
            if room.tag != "Bedroom":
                r.rooms[key] = replace(room, slots=slots)
    configure_payouts(r, config)
    if "job_cost" in config:
        cost = integer(config["job_cost"])
        if cost > r.config["rounds_per_month"]:
            raise ValueError("Contract exceeds a player's monthly actions")
        for card in r.scenario["jobs"]["contracts"]:
            r.scenario["household"]["event_tokens"][card] = cost
    for room, name in config["shifts"].items():
        r.scenario["jobs"]["shifts"][room]["name"] = name
    for key, c in r.cards.items():
        price = c.price
        if c.rooms and config["flat"]:
            price = c.vp
        if c.category == "Amenity" and config.get("amenity"):
            price = integer(config["amenity"], 1)
        name = config["names"].get(c.id, c.name)
        vp = c.vp
        if (
            config.get("premium")
            and c.category == "Décor"
            and c.price == 3
            and c.slots == 1
        ):
            price, vp = 4, 3
        if config.get("premium") and c.rooms and c.vp == 4:
            price = 5
        r.cards[key] = replace(c, price=price, name=name, vp=vp)
        if config.get("edition") and c.effect["op"] == "contract":
            r.scenario["jobs"]["contracts"][c.id]["name"] = name
    if "challenge" in config:
        r.config["challenge_surcharge"] = integer(config["challenge"])
    return r
