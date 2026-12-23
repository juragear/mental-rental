"""The same deck, economy and initial deal with one shared-room privilege."""

from dataclasses import replace

from .jobs import jobs
from .model import Rules, SCENARIO, integer, read


def elegant(
    wage: int | None = None, *, contracts: bool = True, shifts: bool = True
) -> Rules:
    if contracts and not shifts:
        raise ValueError("A job card needs a shared room")
    cfg = read(SCENARIO.with_name("elegant.json"))
    pay = integer(cfg["shared_shift"], 1)
    points = integer(cfg["amenity_points"], 1)
    r = jobs(wage, contracts)
    # Preserve physical copies, prices, room restrictions and goal categories.
    for k, c in r.cards.items():
        if c.rooms:
            r.cards[k] = replace(
                c,
                effect={"op": "printed"},
                vp=points if c.category == "Amenity" else c.vp,
            )
    run = r.scenario
    run.pop("powers")
    run.update(id=cfg["id"], elegant=cfg)
    rooms = [x for x, room in r.rooms.items() if room.tag != "Bedroom" and shifts]
    run["territory"].update(keys=dict.fromkeys(rooms, "Work"), adjacent=0, memory=0)
    run["jobs"]["shifts"] = {
        x: dict(name="Shared shift", pay=pay, draw="") for x in rooms
    }
    if not shifts:
        run.pop("jobs")
    return r


def restore(feature: str) -> Rules:
    """Separate one-feature diagnostics for the matched comparison."""
    r = elegant()
    old = jobs()
    r.scenario["diagnostic"] = feature
    if feature == "shifts":
        # Change only the old four jobs, retaining the new bathroom shift.
        r.scenario["jobs"]["shifts"].update(old.scenario["jobs"]["shifts"])
    elif feature in ("utility", "decor"):
        category = "Amenity" if feature == "utility" else "Décor"
        for k, c in old.cards.items():
            if c.category == category:
                r.cards[k] = c
        if feature == "utility":
            r.scenario["powers"] = dict(
                rooms={}, decor={}, utility=old.scenario["powers"]["utility"]
            )
    else:
        raise ValueError("Unknown feature")
    return r
