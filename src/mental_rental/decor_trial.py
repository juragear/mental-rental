"""Furnishing trial. Each installed décor piece can earn a single live point."""

from .model import Card, Rules, State
from .territory import adjacent
from .open_cards import OPEN_DECOR, open_decor

DECOR: dict[str, str] = {
    "F01": "+1 VP if this bedroom is on a corner of the house.",
    "F02": "+1 VP if this bedroom contains an amenity.",
    "F03": "+1 VP if you also display décor in a communal room.",
    "F04": "+1 VP if a neighbouring room is full.",
    "F05": "+1 VP if you own at least three installed furnishings, including this one.",
    "F11": "+1 VP if three one-slot furnishings share the kitchen.",
    "F12": "+1 VP if you own another kitchen furnishing.",
    "F13": "+1 VP if a room next to the kitchen contains décor.",
    "F14": "+1 VP if another housemate has furnished the kitchen too.",
    "F15": "+1 VP if the living room is full.",
    "F21": "+1 VP if another housemate displays décor in the living room.",
    "F22": "+1 VP if a bedroom next to the living room has any furniture.",
    "F23": "+1 VP if you own an installed amenity anywhere in the house.",
    "F24": "+1 VP if another housemate supplies an amenity in the living room.",
    "F25": "+1 VP if at least two other rooms contain décor.",
    "F31": "+1 VP if the garage is full.",
    "F32": "+1 VP if you own an installed two-slot furnishing.",
    "F33": "+1 VP if at least two rooms next to the garage have furniture.",
    "F34": "+1 VP if you have furniture in at least three communal rooms including the garage.",
    "F35": "+1 VP if the bathroom and laundry both have furniture.",
    "F41": "+1 VP if another room has a Monstera, Herb pots or Orchid.",
    "F42": "+1 VP if you have furniture in both the bathroom and laundry.",
    "F43": "+1 VP if another housemate has a one-slot furnishing here.",
    "F44": "+1 VP if you have furniture in your bedroom.",
    "F45": "+1 VP if at least three housemates display décor anywhere in the house.",
}

REFIT: dict[str, str] = {
    "F12": "+1 VP if the kitchen has an amenity.",
    "F15": "+1 VP if another housemate has décor in the kitchen or living room.",
    "F24": "+1 VP if another housemate also has furniture in the living room.",
}


def decor_text(r: Rules) -> dict[str, str]:
    if r.scenario.get("card_trial", {}).get("variant") == "open":
        return OPEN_DECOR.copy()
    if r.scenario.get("card_trial", {}).get("variant") == "refit":
        return DECOR | REFIT
    return DECOR.copy()


def _refit_point(
    code: str, owner: str, items: list[tuple[str, str, str, Card]]
) -> bool:
    if code == "F12":
        return any(t == "R05" and c.category == "Amenity" for _, _, t, c in items)
    if code == "F15":
        return any(
            q != owner and t in ("R05", "R06") and c.category == "Décor"
            for _, q, t, c in items
        )
    if code == "F24":
        return any(q != owner and t == "R06" for _, q, t, _ in items)
    raise ValueError(f"Unknown refit effect {code}")


def active_decor(r: Rules, s: State) -> set[str]:
    """Return instance IDs. Neighbours share an edge. Only public placements count."""
    if r.scenario.get("card_trial", {}).get("variant") == "open":
        return open_decor(r, s)
    items = [(k, p, t, r.cards[k]) for k, (p, t) in s.installed.items()]
    active = set()
    occupied: dict[str, int] = {}
    for _, _, t, c in items:
        occupied[t] = occupied.get(t, 0) + c.slots
    full = {t for t, n in occupied.items() if n == r.rooms[t].slots}
    art = [(k, p, t, c.id) for k, p, t, c in items if c.category == "Décor"]
    refit = r.scenario.get("card_trial", {}).get("variant") == "refit"
    for k, p, t, code in art:
        if code not in DECOR:
            raise ValueError(f"Unknown décor {code}")
        match code:
            case _ if refit and code in REFIT:
                yes = _refit_point(code, p, items)
            case "F01":
                yes = s.layout.index(t) in (0, 2, 6, 8)
            case "F02":
                yes = any(u == t and c.category == "Amenity" for _, _, u, c in items)
            case "F03":
                yes = any(q == p and not r.rooms[u].beds for _, q, u, _ in art)
            case "F04":
                yes = any(adjacent(s, t, u) for u in full)
            case "F05":
                yes = sum(p == q for _, q, _, _ in items) >= 3
            case "F11":
                yes = sum(u == t for _, _, u, _ in items) == 3
            case "F12":
                yes = any(q == p and u == t and i != k for i, q, u, _ in items)
            case "F13":
                yes = any(adjacent(s, t, u) for _, _, u, _ in art)
            case "F14":
                yes = any(q != p and u == t for _, q, u, _ in items)
            case "F15":
                yes = "R06" in full
            case "F21":
                yes = any(q != p and u == t for _, q, u, _ in art)
            case "F22":
                yes = any(r.rooms[u].beds and adjacent(s, t, u) for u in occupied)
            case "F23":
                yes = any(q == p and c.category == "Amenity" for _, q, _, c in items)
            case "F24":
                yes = any(
                    q != p and u == t and c.category == "Amenity"
                    for _, q, u, c in items
                )
            case "F25":
                yes = len({u for _, _, u, _ in art}) >= 3
            case _:
                yes = _garage_or_wash(r, s, p, t, code, items, art, occupied, full)
        if yes:
            active.add(k)
    return active


def _garage_or_wash(
    r: Rules,
    s: State,
    p: str,
    t: str,
    code: str,
    items: list[tuple[str, str, str, Card]],
    art: list[tuple[str, str, str, str]],
    occupied: dict[str, int],
    full: set[str],
) -> bool:
    match code:
        case "F31":
            return t in full
        case "F32":
            return any(q == p and c.slots == 2 for _, q, _, c in items)
        case "F33":
            return sum(adjacent(s, t, u) for u in occupied) >= 2
        case "F34":
            return (
                len({u for _, q, u, _ in items if p == q and not r.rooms[u].beds}) >= 3
            )
        case "F35":
            return {"R07", "R08"} <= occupied.keys()
        case "F41":
            return any(u != t and i in ("F01", "F11", "F41") for _, _, u, i in art)
        case "F42":
            return {"R07", "R08"} <= {u for _, q, u, _ in items if q == p}
        case "F43":
            return any(q != p and u == t and c.slots == 1 for _, q, u, c in items)
        case "F44":
            return any(q == p and u == s.players[p].room for _, q, u, _ in items)
        case "F45":
            return len({q for _, q, _, _ in art}) >= 3
    raise ValueError(f"Unknown décor {code}")
