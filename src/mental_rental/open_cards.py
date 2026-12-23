"""Open House décor. Every bonus is visible in the room or one edge away."""

from functools import lru_cache

from .model import Card, Rules, State


OPEN_DECOR = {
    "F01": "+1 VP in a corner bedroom.",
    "F02": "+1 VP with an amenity in this bedroom.",
    "F03": "+1 VP with another piece of décor in this bedroom.",
    "F04": "+1 VP next to a full room.",
    "F05": "+1 VP when this bedroom is full.",
    "F11": "+1 VP with three one-slot pieces in the kitchen.",
    "F12": "+1 VP with an amenity in the kitchen.",
    "F13": "+1 VP next to a room with décor.",
    "F14": "+1 VP when another housemate also furnishes the kitchen.",
    "F15": "+1 VP if another housemate has décor here or next door.",
    "F21": "+1 VP with another housemate’s décor in the living room.",
    "F22": "+1 VP next to a room with an amenity.",
    "F23": "+1 VP with an amenity in the living room.",
    "F24": "+1 VP when another housemate also furnishes the living room.",
    "F25": "+1 VP when two or more neighbouring rooms have décor.",
    "F31": "+1 VP when the garage is full.",
    "F32": "+1 VP with a two-slot piece in the garage.",
    "F33": "+1 VP next to at least two furnished rooms.",
    "F34": "+1 VP if another housemate has furniture next door.",
    "F35": "+1 VP next to a room with a two-slot piece.",
    "F41": "+1 VP with another piece of décor in this room.",
    "F42": "+1 VP with another housemate’s amenity in this room.",
    "F43": "+1 VP with another housemate’s one-slot piece here.",
    "F44": "+1 VP next to a room you also furnish.",
    "F45": "+1 VP when another housemate also furnishes this room.",
}


@lru_cache(maxsize=256)
def _edges(layout: tuple[str, ...]) -> dict[str, tuple[str, ...]]:
    """Index only edge neighbours. Layout is public and fixed during the game."""
    return {
        room: tuple(
            other
            for j, other in enumerate(layout)
            if abs(i // 3 - j // 3) + abs(i % 3 - j % 3) == 1
        )
        for i, room in enumerate(layout)
    }


Pieces = dict[str, list[tuple[str, Card]]]


def _point(
    code: str, p: str, t: str, pieces: Pieces, full: set[str], near: tuple[str, ...]
) -> bool:
    here = pieces[t]
    match code:
        case "F01":
            return len(near) == 2
        case "F02" | "F12" | "F23":
            return any(c.category == "Amenity" for _, c in here)
        case "F03" | "F41":
            return sum(c.category == "Décor" for _, c in here) > 1
        case "F04":
            return any(u in full for u in near)
        case "F05" | "F31":
            return t in full
        case "F11":
            return len(here) == 3
        case "F13" | "F25":
            needed = 2 if code == "F25" else 1
            return (
                sum(any(c.category == "Décor" for _, c in pieces[u]) for u in near)
                >= needed
            )
        case "F14" | "F24" | "F45":
            return any(q != p for q, _ in here)
        case "F15":
            return any(
                q != p and c.category == "Décor"
                for u in (t, *near)
                for q, c in pieces[u]
            )
        case "F21":
            return any(q != p and c.category == "Décor" for q, c in here)
        case "F22":
            return any(c.category == "Amenity" for u in near for _, c in pieces[u])
        case "F32":
            return any(c.slots == 2 for _, c in here)
        case "F33":
            return sum(bool(pieces[u]) for u in near) >= 2
        case "F34":
            return any(q != p for u in near for q, _ in pieces[u])
        case "F35":
            return any(c.slots == 2 for u in near for _, c in pieces[u])
        case "F42":
            return any(q != p and c.category == "Amenity" for q, c in here)
        case "F43":
            return any(q != p and c.slots == 1 for q, c in here)
        case "F44":
            return any(q == p for u in near for q, _ in pieces[u])
    raise ValueError(f"Unknown Open House décor {code}")


def open_decor(r: Rules, s: State) -> set[str]:
    pieces: Pieces = {t: [] for t in r.rooms}
    sized: dict[str, int] = {}
    for k, (p, t) in s.installed.items():
        card = r.cards[k]
        pieces[t].append((p, card))
        sized[t] = sized.get(t, 0) + card.slots
    full = {t for t, n in sized.items() if n == r.rooms[t].slots}
    edges = _edges(tuple(s.layout))
    return {
        k
        for k, (p, t) in s.installed.items()
        if r.cards[k].category == "Décor"
        and _point(r.cards[k].id, p, t, pieces, full, edges[t])
    }
