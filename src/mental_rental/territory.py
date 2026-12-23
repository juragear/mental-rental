"""Optional one-use privileges, public reputation and conditional furnishing points."""

from collections import Counter
from dataclasses import dataclass
from .jobs import contract
from .powers import draw, offer, room_effect, available, bonuses, F
from .model import Rules, State, integer


@dataclass(frozen=True)
class Action:
    kind: str
    card: str = ""
    room: str = ""
    targets: tuple[str, ...] = ()
    returns: tuple[str, ...] = ()
    mode: str = ""
    approvals: tuple[str, ...] = ()


def slots(r: Rules, s: State, room: str) -> Counter[str]:
    result: Counter[str] = Counter()
    for k, (owner, place) in s.installed.items():
        if place == room:
            result[owner] += r.cards[k].slots
    return result


def control(r: Rules, s: State, room: str) -> str | None:
    leaders = slots(r, s, room).most_common(2)
    if not leaders or len(leaders) == 2 and leaders[0][1] == leaders[1][1]:
        return None
    return leaders[0][0]


def adjacent(s: State, a: str, b: str) -> bool:
    i, j = divmod(s.layout.index(a), 3)
    x, y = divmod(s.layout.index(b), 3)
    return abs(i - x) + abs(j - y) == 1


def style_point(r: Rules, s: State, k: str) -> int:
    p, room = s.installed[k]
    code = r.cards[k].id
    own = {i: x for i, (q, x) in s.installed.items() if q == p}
    places = set(own.values())
    home = s.players[p].room
    here = [i for i, x in own.items() if x == room]
    counts = slots(r, s, room)
    if code == "F01":
        return int(adjacent(s, room, "R05"))
    if code == "F02":
        return int(bool(s.players[p].banked))
    if code == "F03":
        return int(any(i != k and r.cards[i].id == code for i in own))
    if code == "F04":
        return int(sum(counts.values()) < r.rooms[room].slots)
    if code == "F05":
        return int(len(own) >= 3)
    if code == "F11":
        return int("R08" in places)
    if code == "F12":
        return int(len(here) > 1)
    if code == "F13":
        return int(any(adjacent(s, room, x) for x in places))
    if code == "F14":
        return int(len(counts) > 1)
    if code == "F15":
        return int(control(r, s, room) == p == control(r, s, "R06"))
    if code == "F21":
        return int(len(counts) >= 3)
    if code == "F22":
        return int(adjacent(s, home, room))
    if code == "F23":
        return int(any(r.cards[i].category == "Amenity" for i in here))
    if code == "F24":
        return int(len(counts) > 1 and control(r, s, room) == p)
    if code == "F25":
        return int(sum(counts.values()) == r.rooms[room].slots)
    return other_point(r, s, p, room, code, own)


def other_point(
    r: Rules, s: State, p: str, room: str, code: str, own: dict[str, str]
) -> int:
    places = set(own.values())
    if code == "F31":
        return int(
            sum(r.rooms[x].tag != "Bedroom" and control(r, s, x) == p for x in places)
            >= 2
        )
    if code == "F32":
        return int(any(r.cards[i].category == "Amenity" for i in own))
    if code == "F33":
        return int(
            any(
                adjacent(s, room, x) and control(r, s, x) not in (None, p)
                for x in r.rooms
            )
        )
    if code == "F34":
        return int(len(places) >= 3)
    if code == "F35":
        return int(sum(r.cards[i].slots == 2 for i in own) >= 2)
    if code == "F41":
        return int(list(own.values()).count(room) == 1)
    if code == "F42":
        return int({"R07", "R08"} <= places)
    if code == "F43":
        return int(any(adjacent(s, room, x) and control(r, s, x) == p for x in places))
    if code == "F44":
        return int(s.players[p].room not in places)
    if code == "F45":
        return int({"R06", "R09"} <= places)
    raise ValueError("Unknown style")


def extra(r: Rules, s: State, k: str) -> int:
    if r.cards[k].effect["op"] == "decor":
        return style_point(r, s, k)
    tag = r.scenario.get("territory", {}).get("decor", {}).get(r.cards[k].id)
    if not tag:
        return 0
    p, room = s.installed[k]
    counts = slots(r, s, room)
    if tag == "Shared":
        return int(len(counts) > 1)
    if tag == "Pair":
        return int(counts[p] > r.cards[k].slots)
    if tag == "Neighbour":
        return int(
            any(q == p and adjacent(s, room, x) for q, x in s.installed.values())
        )
    if tag == "Control":
        return int(control(r, s, room) == p)
    if tag == "Full":
        return int(sum(counts.values()) == r.rooms[room].slots)
    raise ValueError("Unknown decor condition")


@dataclass(frozen=True)
class Key:
    room: str
    owner: str
    reward: int
    fee: int
    nearby: bool


def power_key(
    r: Rules, s: State, p: str, a: Action, room: str, owner: str, near: bool
) -> Key | None:
    value = offer(r, s, p, room, a.kind, a.card, a.mode, bool(a.approvals))
    if value is None:
        return None
    if room == "R09":
        pending = bonuses(r, s, p, a.kind, a.card, a.mode, False)
        if available(s, F) <= sum(deck == F for _, deck in pending.values()):
            return None
    cfg = r.scenario["territory"]
    fee = 0 if owner == p else integer(cfg["fee"])
    reward = value + near * integer(cfg["adjacent"])
    if value and reward <= fee:
        return None
    # Guests can pay for card and action powers from available funds.
    if reward < fee and s.players[p].cash < fee - reward + (
        r.cards[a.card].price
        + (r.config["challenge_surcharge"] if a.mode == "challenge" else 0)
        if a.kind == "Play"
        else 0
    ):
        return None
    return Key(room, owner, reward, fee, near)


def shift_bonus(r: Rules, s: State, room: str) -> int:
    """Premium over ordinary work. Count occupied slots, irrespective of owner."""
    if r.scenario.get("table", {}).get("room_income"):
        return sum(slots(r, s, room).values())
    return int(r.scenario["jobs"]["shifts"][room]["pay"]) - r.config["work_wage"]


def job_keys(
    r: Rules, s: State, p: str, a: Action, room: str, owner: str, near: bool
) -> list[Key]:
    cfg = r.scenario["jobs"]
    base = 0
    if a.kind == "Work":
        shift = cfg["shifts"][room]
        if shift["draw"] and not available(s, shift["draw"]):
            return []
        base = shift_bonus(r, s, room)
    reward = base + near * r.scenario["territory"]["adjacent"]
    maximum = 0 if owner == p else cfg["max_fee"]
    if owner != p and r.scenario.get("table", {}).get("room_income"):
        if a.kind == "Work":
            bonus = sum(
                r.cards[i].effect["amount"]
                for i in s.active_events
                if r.cards[i].effect["op"] == "work_bonus"
            )
            maximum = r.config["work_wage"] + reward + bonus
        else:
            maximum = r.cards[a.card].effect["amount"]
    return [Key(room, owner, reward, fee, near) for fee in range(maximum + 1)]


def keys(r: Rules, s: State, p: str, a: Action) -> list[Key]:
    cfg = r.scenario.get("territory")
    if not cfg or a.kind not in ("Work", "Draw", "Play", "Event"):
        return []
    triggers = {a.kind}
    if a.kind == "Play" and r.cards[a.card].price >= 3:
        triggers.add("Costly install")
    if a.kind == "Work":
        triggers.add("Early shift" if s.round == 1 else "Late shift")
    if s.actions[p] == 1:
        triggers.add("Last action")
    if s.players[p].cash < s.players[p].rent:
        triggers.add("Low cash")
    required = contract(r, a.kind, a.card)
    result: list[Key] = []
    for room, condition in sorted(cfg["keys"].items()):
        if (
            room != required if required else condition not in triggers
        ) or room in s.spent_keys:
            continue
        owner = control(r, s, room)
        if not owner:
            continue
        near = "elegant" not in r.scenario and adjacent(s, s.players[p].room, room)
        if room in r.scenario.get("jobs", {}).get("shifts", {}):
            result.extend(job_keys(r, s, p, a, room, owner, near))
            continue
        if "powers" in r.scenario:
            if key := power_key(r, s, p, a, room, owner, near):
                result.append(key)
            continue
        reward = integer(cfg["reward"], 1) + near * integer(cfg["adjacent"])
        fee = 0 if owner == p else integer(cfg["fee"])
        if fee < reward:
            result.append(Key(room, owner, reward, fee, near))
    return result


def use_key(
    r: Rules, before: State, after: State, p: str, a: Action, key: Key, signature: str
) -> None:
    if r.scenario.get("table", {}).get("room_income"):
        integer(key.fee)
        integer(key.reward)
    if key not in keys(r, before, p, a) or signature != key.owner:
        raise ValueError("Invalid room key or missing controller approval")
    after.players[p].cash += key.reward - key.fee
    after.players[key.owner].cash += key.fee
    if key.room in r.scenario.get("jobs", {}).get("shifts", {}):
        deck = r.scenario["jobs"]["shifts"][key.room]["draw"]
        if deck and a.kind == "Work":
            draw(r, after, p, deck, set())
    elif "powers" in r.scenario:
        room_effect(r, before, after, p, key.room, a.mode)
    after.spent_keys.append(key.room)


def remember(r: Rules, s: State, broken: tuple[str, ...]) -> None:
    if len(set(broken)) != len(broken) or not set(broken) <= s.players.keys():
        raise ValueError("Invalid public reveal")
    duration = integer(r.scenario["territory"]["memory"])
    s.spent_keys.clear()
    s.distrust = {p: m for p, m in s.distrust.items() if m > s.month}
    if duration:
        s.distrust.update(dict.fromkeys(broken, s.month + duration))
