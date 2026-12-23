"""House powers v1. Bonus draws never trigger another draw effect."""

from .model import Rules, State

F = "furnishings"
OPPORTUNITIES = "opportunities"


def available(s: State, deck: str) -> int:
    return len(s.decks[deck]) + len(s.discards[deck])


def drawable(r: Rules, s: State, deck: str) -> bool:
    if deck == OPPORTUNITIES and r.scenario.get("table", {}).get("once"):
        return bool(s.decks[deck])
    return bool(available(s, deck))


def utility_ops(r: Rules, s: State, p: str) -> set[str]:
    return {
        r.cards[k].effect["op"] for k, (owner, _) in s.installed.items() if owner == p
    }


def preference(r: Rules, k: str, ops: set[str]) -> int:
    c = r.cards[k]
    if c.goal:
        return int("study" in ops and c.vp == 2) + int(
            "cabinet" in ops and r.scenario["household"]["event_tokens"][c.id] == 1
        )
    return int("pantry" in ops and c.category == "Amenity") + int(
        "storage" in ops and c.price <= 2
    )


def draw(r: Rules, s: State, p: str, deck: str, ops: set[str]) -> None:
    if not drawable(r, s, deck):
        return
    n = 1
    if deck == OPPORTUNITIES:
        if "study" in ops:
            n = 2
        if "cabinet" in ops:
            n = 3
    elif ops & {"pantry", "storage"}:
        n = 3
    pile = s.decks[deck]
    if deck == OPPORTUNITIES and r.scenario.get("table", {}).get("once"):
        n = min(n, len(pile))
    if len(pile) < n and s.discards[deck]:
        tail = s.discards[deck]
        s.streams.shuffle(deck, tail)
        pile.extend(tail)
        s.discards[deck] = []

    def rank(i: int) -> int:
        return preference(r, pile[i], ops - {"study"} if i >= 2 else ops)

    index = max(range(min(len(pile), n)), key=rank)
    s.players[p].hand.append(pile.pop(index))


def bonuses(
    r: Rules, s: State, p: str, kind: str, card: str, mode: str, shared: bool
) -> dict[str, tuple[int, str]]:
    ops = utility_ops(r, s, p)
    effects: dict[str, tuple[int, str]] = {}
    if kind == "Work":
        if s.round == 1:
            effects["freelance"] = (1, "")
        elif s.players[p].cash < s.players[p].rent:
            effects["barber"] = (2, "")
    if kind == "Draw":
        effects["rack" if mode == F else "recipe"] = (1, "")
    if kind == "Event":
        if shared:
            effects["freezer"] = (2, "")
        else:
            effects["projector"] = (1, "")
        effects["sound"] = (0, F)
    if kind == "Play":
        c = r.cards[card]
        if c.category == "Décor":
            effects["console"] = (0, OPPORTUNITIES)
            if "R05" in c.rooms:
                effects["catering"] = (0, F)
        else:
            effects["notice"] = (0, F)
        if r.rooms[c.rooms[0]].tag == "Bedroom":
            effects["safe"] = (1, "")
        if c.slots == 2:
            effects["bench"] = (2, "")
        else:
            effects["iron"] = (1, "")
        if mode == "challenge":
            effects["repair"] = (1, "")
    return {k: v for k, v in effects.items() if k in ops}


def apply_bonuses(
    r: Rules, s: State, p: str, effects: dict[str, tuple[int, str]], cap: int | None
) -> None:
    amount = sum(v for v, _ in effects.values())
    s.players[p].cash += amount if cap is None else min(cap, amount)
    for _, deck in effects.values():
        if deck:
            draw(r, s, p, deck, set())


def offer(
    r: Rules, s: State, p: str, room: str, kind: str, card: str, mode: str, shared: bool
) -> int | None:
    # None means unavailable. Zero is a non-cash power.
    v = s.players[p]
    if room == "R01":
        return 2
    if room == "R02" and available(s, F):
        return 0
    if room == "R03" and available(s, OPPORTUNITIES):
        return 0
    if room == "R04":
        return min(2, v.rent - v.cash)
    if room == "R05":
        return 1
    if (
        room == "R06"
        and s.round == 1
        and not shared
        and r.scenario["household"]["event_tokens"][r.cards[card].id] == 2
    ):
        return 0
    if room == "R07" and p in s.distrust:
        return 0
    if room == "R08" and available(s, OPPORTUNITIES if mode == F else F):
        return 0
    if room == "R09" and available(s, F):
        return 0
    return None


def room_effect(
    r: Rules, before: State, s: State, p: str, room: str, mode: str
) -> None:
    if room == "R02":
        draw(r, s, p, F, set())
    elif room == "R03":
        draw(r, s, p, OPPORTUNITIES, set())
    elif room == "R05":
        recipient = min(
            (q for q in before.order if q != p), key=lambda q: before.players[q].cash
        )
        s.players[recipient].cash += 1
    elif room == "R06":
        s.actions[p] += 1
    elif room == "R07":
        s.distrust.pop(p, None)
    elif room == "R08":
        draw(r, s, p, OPPORTUNITIES if mode == F else F, set())
    elif room == "R09":
        draw(r, s, p, F, {"pantry"})
    elif room not in {"R01", "R04"}:
        raise ValueError("Unknown room power")
