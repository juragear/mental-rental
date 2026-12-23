"""Keyless amenity trial v1. Read the board before paying the agreed fee.

Draws refer to furnishings. The caller deals to the user first, up to the
remaining supply, and applies any full-room reward separately. Host awards
come from the bank and never replace the price negotiated by the players.
"""

from dataclasses import dataclass

from .model import Rules, State
from .territory import adjacent, slots


@dataclass(frozen=True)
class Benefit:
    cash: int = 0
    draws: int = 0
    host_cash: int = 0
    host_draws: int = 0
    refund: int = 0


AMENITIES: dict[str, str] = {
    "F06": "Take $4 for a freelance gig.",
    "F07": "Draw one furnishing and take back your action token.",
    "F09": "Draw one furnishing and take $1.",
    "F10": "Take $3, or $5 if you already have at least $8.",
    "F16": "Take $2 plus $1 per player with furniture in the kitchen.",
    "F17": "Take $3 and take back your action token.",
    "F18": "Draw one furnishing. Take $2 if the kitchen has décor.",
    "F19": "Draw one furnishing. If you are a guest, the owner takes $2.",
    "F20": "Take $5 in grocery savings.",
    "F27": "Draw one furnishing. If you are a guest, the owner draws one too.",
    "F28": "Take $3, or $5 if you are a guest.",
    "F29": "Take $1 plus $1 per room where you own furniture.",
    "F30": "Take $2 plus $1 per furnished room sharing an edge with the living room.",
    "F36": "Draw one furnishing. Take $2 if you own a two-slot furnishing.",
    "F38": "Draw one furnishing, or two if the rack is alone in the garage.",
    "F39": "Take $4. Take back your action token if your bedroom borders the garage.",
    "F47": "Take $2 plus $1 per piece of décor you own on the board.",
    "F48": "Take $3, or $5 if the laundry has an empty slot.",
    "F49": "Take $3 plus $1 per eviction strike.",
    "F50": "Take $4. If you are a guest, the owner takes $1 in tips.",
}


OPEN_AMENITIES = {
    "F07": "Draw one furnishing, or two if this bedroom is full.",
    "F10": "Take $3, or $5 if this bedroom has décor.",
    "F17": "Take $3. If you are a guest, the owner takes $2.",
    "F29": "Take $2 plus $1 per piece in the living room.",
    "F36": "Draw one furnishing. Take $2 if two housemates share the garage.",
    "F39": "Take $4, or $5 if your bedroom borders the garage.",
    "F47": "Take $3 plus $1 per piece of décor in the laundry.",
    "F49": "Take $3 plus $1 per bedroom next to the bathroom.",
}


def amenity_text(r: Rules) -> dict[str, str]:
    if r.scenario.get("card_trial", {}).get("variant") == "open":
        return AMENITIES | OPEN_AMENITIES
    return AMENITIES.copy()


def _open_benefit(
    r: Rules, s: State, p: str, code: str, room: str, guest: bool
) -> Benefit:
    if code == "F07":
        full = sum(slots(r, s, room).values()) == r.rooms[room].slots
        return Benefit(draws=2 if full else 1)
    if code == "F10":
        art = any(
            t == room and r.cards[k].category == "Décor"
            for k, (_, t) in s.installed.items()
        )
        return Benefit(cash=5 if art else 3)
    if code == "F17":
        return Benefit(cash=3, host_cash=2 if guest else 0)
    if code == "F29":
        return Benefit(cash=2 + sum(t == room for _, t in s.installed.values()))
    if code == "F36":
        return Benefit(draws=1, cash=2 if len(slots(r, s, room)) >= 2 else 0)
    if code == "F39":
        return Benefit(cash=5 if adjacent(s, s.players[p].room, room) else 4)
    if code == "F47":
        art_count = sum(
            t == room and r.cards[k].category == "Décor"
            for k, (_, t) in s.installed.items()
        )
        return Benefit(cash=3 + art_count)
    if code == "F49":
        beds = sum(adjacent(s, room, t) for t, tile in r.rooms.items() if tile.beds)
        return Benefit(cash=3 + beds)
    raise ValueError("Unsupported Open House amenity")


def _private_and_kitchen(
    r: Rules, s: State, p: str, code: str, room: str, guest: bool
) -> Benefit:
    if code == "F06":
        return Benefit(cash=4)
    if code == "F07":
        return Benefit(draws=1, refund=1)
    if code == "F09":
        return Benefit(cash=1, draws=1)
    if code == "F10":
        return Benefit(cash=5 if s.players[p].cash >= 8 else 3)
    if code == "F16":
        return Benefit(cash=2 + len(slots(r, s, room)))
    if code == "F17":
        return Benefit(cash=3, refund=1)
    if code == "F18":
        decorated = any(
            place == room and r.cards[i].category == "Décor"
            for i, (_, place) in s.installed.items()
        )
        return Benefit(cash=2 if decorated else 0, draws=1)
    if code == "F19":
        return Benefit(draws=1, host_cash=2 if guest else 0)
    if code == "F20":
        return Benefit(cash=5)
    raise ValueError("Unsupported kitchen or bedroom amenity")


def benefit(r: Rules, s: State, p: str, k: str) -> Benefit:
    """Pure entitlement for a single activation. The caller checks permission."""
    if k not in s.installed or k not in r.cards or p not in s.players:
        raise ValueError("Unknown user or missing furnishing")
    code = r.cards[k].id
    owner, room = s.installed[k]
    guest = owner != p
    if r.cards[k].category != "Amenity" or code not in AMENITIES:
        raise ValueError("Unsupported amenity")
    if guest and r.rooms[room].beds:
        raise ValueError("Bedroom furnishings are private")
    if (
        r.scenario.get("card_trial", {}).get("variant") == "open"
        and code in OPEN_AMENITIES
    ):
        return _open_benefit(r, s, p, code, room, guest)
    if code < "F21":
        return _private_and_kitchen(r, s, p, code, room, guest)
    if code == "F27":
        return Benefit(draws=1, host_draws=int(guest))
    if code == "F28":
        return Benefit(cash=5 if guest else 3)
    if code == "F29":
        rooms = {t for q, t in s.installed.values() if q == p}
        return Benefit(cash=1 + len(rooms))
    if code == "F30":
        furnished = {t for _, t in s.installed.values()}
        return Benefit(cash=2 + sum(adjacent(s, room, t) for t in furnished))
    if code == "F36":
        large = any(
            q == p and r.cards[i].slots == 2 for i, (q, _) in s.installed.items()
        )
        return Benefit(cash=2 if large else 0, draws=1)
    if code == "F38":
        alone = sum(t == room for _, t in s.installed.values()) == 1
        return Benefit(draws=2 if alone else 1)
    if code == "F39":
        nearby = adjacent(s, s.players[p].room, room)
        return Benefit(cash=4, refund=int(nearby))
    if code == "F47":
        decor = sum(
            q == p and r.cards[i].category == "Décor"
            for i, (q, _) in s.installed.items()
        )
        return Benefit(cash=2 + decor)
    if code == "F48":
        space = sum(slots(r, s, room).values()) < r.rooms[room].slots
        return Benefit(cash=5 if space else 3)
    if code == "F49":
        return Benefit(cash=3 + s.strikes)
    if code == "F50":
        return Benefit(cash=4, host_cash=int(guest))
    raise ValueError("Unsupported amenity")
