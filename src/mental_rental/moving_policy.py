"""Scores use one player's private inventory and the public board only."""

from dataclasses import dataclass, replace
from random import Random
from .moving_five import reworked, options, value
from .moving import (
    EXTRA_DRAW,
    ROOM_IP,
    ROOM_CASH,
    View,
    STYLES,
    SEATS,
    can_host,
    can_prepare,
    order,
)


@dataclass(frozen=True)
class Choice:
    score: float
    kind: str
    room: int = -1
    card: str = ""
    owner: int = -1
    cost: int = 0


COSTS = {
    "1E": "DVD",
    "1G": "Popcorn",
    "2E": "Guitar",
    "2G": "Microphone",
    "2L": "Speakers",
    "3E": "Playing cards",
    "3L": "Playing cards",
    "4E": "Pizza",
    "4G": "Pizza",
    "5E": "Blanket",
    "6E": "Blanket",
    "7E": "Camera",
    "7G": "Pizza",
    "8E": "Popcorn|Blanket",
    "9E": "Guitar",
    "9G": "DVD",
    "9L": "DVD",
    "10E": "Projector",
    "10G": "Microphone",
    "11E": "Drinks",
    "11G": "Popcorn",
    "12E": "Projector",
    "13E": "Fairy lights",
    "14E": "Microphone",
    "15E": "DVD",
    "15G": "Camera",
    "16E": "Blanket",
    "16G": "Blanket",
    "17E": "Camera",
    "17G": "Microphone",
    "18E": "Speakers",
    "18L": "Speakers",
    "20E": "Speakers|Guitar",
    "20L": "DVD",
}
EARN = [10, 11, 10, 11, 10, 12, 10, 9, 6, 8, 10, 9, 8, 9, 9, 7, 8, 12, 12, 9]
GROW = [2, 2, 1.2, 2, 2, 2, 2, 2, 2, 1, 1, 1.2, 2, 1.5, 2, 2, 2, 1, 1, 2]
CLEAN = {"5G", "6L", "18G", "19L"}
UNSTARTED = {"6E", "15L", "18E", "18L"}


def cost_item(v: View, k: str) -> str:
    return next((s for s in COSTS.get(k, "").split("|") if s in v.hand), "")


def clean_rooms(v: View) -> list[int]:
    return [r for r in range(len(v.needs)) if v.needs[r] and not v.slots[r]]


def destinations(v: View, k: str) -> list[int]:
    if k in ("6E", "18E"):
        return clean_rooms(v)
    return [
        r
        for r, s in enumerate(v.needs)
        if s
        and (
            (k == "2L" and s in ("Guitar", "Microphone"))
            or (k == "9L" and v.slots[r] == (2 if v.two_items else 1))
            or (k == "20L" and r in (0, 3))
        )
    ]


def legal(v: View, k: str) -> bool:
    if k in v.exhausted:
        return False
    if k == "1L":
        return any(q != v.p and c[-1] != "L" and usable(v, c) for q, c in v.revealed)
    return usable(v, k)


def usable(v: View, k: str) -> bool:
    if k in v.exhausted:
        return False
    if reworked(v, k):
        return bool(options(v, k))
    if k in COSTS and not cost_item(v, k):
        return False
    if k in CLEAN and not v.cleanable:
        return False
    if (
        k in UNSTARTED
        and not (v.clean_house and k == "18E")
        and (not v.activity_deck or not clean_rooms(v))
    ):
        return False
    if k in ("2L", "9L", "20L") and not destinations(v, k):
        return False
    if k in ("4L", "7L", "8G", "8L", "14L") and not v.hand:
        return False
    if k == "19E" and len(v.hand) < 2:
        return False
    if k == "19G" and len(set(v.hand)) < 3:
        return False
    if k == "16L" and not v.top:
        return False
    if k == "13L" and not any(c != k for c in hidden(v)):
        return False
    return v.funds >= {"6G": 4, "13G": 3, "20G": 4, "17L": 2}.get(k, 0)


def hidden(v: View) -> list[str]:
    return [k for k in v.owns if (v.p, k) not in v.revealed]


def current_share(v: View) -> int:
    return max(
        0, v.base_share + v.mess_share * len(v.dirty) - v.rent_credit // len(SEATS)
    )


def dollar(v: View) -> float:
    reserve = current_share(v) + min(20, max(0, v.points[v.p] - 6) * 2)
    excess = v.funds - reserve
    return STYLES[v.p].cash * (1.55 if excess < 0 else 0.45 if excess >= 8 else 0.85)


def ip_value(v: View) -> float:
    return (
        3.45
        if v.goal in (4, 5) and v.points[v.p] < v.goal
        else 1.15
        if v.points[v.p] < v.goal
        else 0.32
    )


def finish_value(v: View) -> float:
    ability = STYLES[v.p].ability
    return (
        ability * min(1, (11 - v.week) / 3) / (1 + 0.13 * len(v.owns))
        - 0.12 * v.strikes
        + int(v.finish_ip) * ip_value(v)
    )


def slot_value(v: View, r: int) -> float:
    a = STYLES[v.p]
    slot = v.slots[r]
    if slot == 2:
        incumbent = v.room_title_holders[r] if v.room_title_holders else -1
        change = -1 if incumbent == v.p else int(incumbent >= 0)
        finish_pay = dollar(v) * v.setup_pay if v.two_items else 0
        return finish_value(v) + change * ip_value(v) + finish_pay
    if v.setup_pay and slot:
        return v.setup_pay * dollar(v)
    if v.room_incentives and slot and r == 0:
        return a.draw
    if v.finish_ip and not v.room_incentives and slot and r in (0, 2):
        return 0.0
    if r == 0 and slot:
        return (
            ip_value(v) + 0.95
            if max(v.points[q] for q in SEATS if q != v.p) > 0
            else 0.05
        )
    vp = ROOM_IP[r][slot]
    money = (
        4
        if v.clean_house and r == 3 and not slot
        else 2
        if v.clean_house and r == 4 and not slot
        else 3
        if v.room_incentives and r == 3 and slot
        else ROOM_CASH[r][slot]
    )
    draw = EXTRA_DRAW[r] if not slot else 0
    if r == 1:
        return (3 * dollar(v) if slot else a.draw) * (1 + a.risk)
    if r == 2 and (not slot or v.room_incentives):
        return (
            a.draw + 0.7
            if set(v.discard).intersection(v.needs)
            else a.draw * bool(v.discard)
        )
    if r == 4 and slot:
        return (1 + a.risk) if clean_rooms(v) else 0
    if r == 5:
        if slot:
            return a.trust + a.risk
        return a.draw * min(2, sum(s not in v.needs for s in v.hand))
    return vp * ip_value(v) + money * dollar(v) + draw * a.draw


def wanted(v: View) -> str:
    options = [
        r for r in range(len(v.needs)) if v.needs[r] and v.needs[r] not in v.hand
    ]
    return v.needs[max(options, key=lambda r: slot_value(v, r))] if options else ""


def least(v: View) -> str:
    return min(
        v.hand,
        key=lambda s: (
            s in v.needs,
            any(s in COSTS.get(k, "").split("|") for k in v.owns),
            -v.hand.count(s),
        ),
    )


def _earn_power(v: View, n: int) -> float:
    d, draw = dollar(v), STYLES[v.p].draw
    if v.clean_house and n == 4:
        return 9 * d + draw - 0.2
    if v.clean_house and n == 18:
        return (12 if len(v.dirty) >= 2 else 10) * d - 0.2
    cash = (v.garage_sale_pay if n == 19 else EARN[n - 1]) + (
        len(v.needs) - len(v.dirty) if n == 10 else 0
    )
    bonus = {5: 1, 9: 2, 11: 1, 15: 2, 16: 1}.get(n, 0) * draw
    return cash * d + bonus - (0.2 if n not in (9, 13, 16, 17) else 0)


def power(v: View, k: str) -> float:
    if reworked(v, k):
        score = max((value(v, k, m) for m in options(v, k)), default=0)
        return score - (v.build_payment - 4) * dollar(v) if k == "20G" else score
    n = int(k[:-1])
    d = dollar(v)
    u = ip_value(v)
    draw = STYLES[v.p].draw
    if k.endswith("E"):
        return _earn_power(v, n)
    if k.endswith("G"):
        cash = {4: 2, 6: -4, 11: 6, 13: -3, 18: 4, 20: -4}.get(n, 0)
        extra = {
            2: draw,
            5: 1,
            9: draw,
            10: 1 if "Microphone" in v.needs else 0,
            16: draw if not v.dirty else 0,
            17: int("Camera" in v.hand),
            18: 1,
            20: draw,
        }
        return GROW[n - 1] * u + cash * d + extra.get(n, 0)
    if n in (2, 9, 20):
        return max(slot_value(v, r) for r in destinations(v, k))
    avail = max(
        (slot_value(v, r) for r in range(len(v.needs)) if v.needs[r] in v.hand),
        default=0.25,
    )
    threat = max(v.points[q] for q in SEATS if q != v.p)
    return {
        1: 2.5,
        3: min(2, threat) * (u + 0.6),
        4: 1.7,
        5: 4 * draw,
        6: 3.2,
        7: avail + draw,
        8: 1.6,
        10: avail,
        11: avail + draw,
        12: avail + 0.45,
        13: 1.4,
        14: 1.8,
        15: 1.8,
        16: max(
            (slot_value(v, r) for r in range(len(v.needs)) if v.needs[r] == v.top),
            default=draw,
        ),
        17: 1.95,
        18: min(1, threat) * (u + 0.8),
        19: 1.5 + 2 * draw,
    }[n]


def cleanup_value(v: View, room: int = -1) -> float:
    a = STYLES[v.p]
    benefit = a.draw if (v.clean_recovers and v.top) or v.clean_house else 0
    wage = dollar(v) * v.clean_shift_pay
    impact = v.mess_share / 2
    can_open = (
        room in v.dirty
        and room < len(v.recipes)
        and v.recipes[room]
        and v.recipes[room][0] in v.hand
    )
    return (
        a.clean
        + 0.3 * v.strikes * impact
        + 0.45 * len(v.dirty) * impact
        + benefit
        + wage
        + 1.5 * bool(can_open)
    )


def evaluate(v: View, rng: Random) -> list[Choice]:
    a = STYLES[v.p]
    acts = [Choice(dollar(v) * 8, "work")]
    possible = False
    for r, s in enumerate(v.needs):
        if s in v.hand:
            possible = True
            acts.append(Choice(slot_value(v, r), "play", r))
            if can_host(v, r):
                acts.append(Choice(finish_value(v) - a.draw, "host", r))
            if can_prepare(v, r):
                ready = any(item in v.hand for item in v.recipes[r][2:])
                score = slot_value(v, r) + dollar(v) * 3 + (2 if ready else -1)
                acts.append(Choice(score, "prepare", r))
    if not possible and any(v.needs):
        acts.append(Choice(1.8 + max(0, 5 - len(v.hand)) * 0.33, "search"))
    for r in v.cleanable:
        acts.append(Choice(cleanup_value(v, r), "clean", r))
    for k in v.owns:
        if legal(v, k):
            acts.append(Choice(power(v, k), "activate", card=k, owner=v.p))
    for q, k in dict.fromkeys(v.revealed + v.private):
        if q == v.p or not legal(v, k):
            continue
        fee = 1 + STYLES[q].markup // 2 + int(v.short[v.p] > 1)
        if fee <= min(a.borrow, v.funds) and legal(replace(v, funds=v.funds - fee), k):
            acts.append(
                Choice(
                    power(v, k) - fee * dollar(v), "activate", card=k, owner=q, cost=fee
                )
            )
    return sorted(acts, key=lambda x: x.score + rng.uniform(-0.43, 0.43), reverse=True)


def pledge(v: View, share: int) -> int:
    if v.points[v.p] >= v.goal and v.funds >= v.escape_cash:
        return min(share, v.funds - v.escape_cash)
    return min(share, v.funds)


def contested(v: View) -> bool:
    leader = max(v.points)
    return (
        leader > 0
        and (v.week == v.last_week or (leader >= v.goal and not v.final_notice))
        and v.points[v.p] == leader
        and v.points.count(leader) > 1
    )


def commit(v: View, offers: list[int], due: int, rng: Random) -> int:
    a = STYLES[v.p]
    offer = offers[v.p]
    if v.rent_tiebreak and contested(v):
        # Late bids can buy the win while also helping keep the lease.
        best = max(
            offers[q] for q in SEATS if q != v.p and v.points[q] == v.points[v.p]
        )
        bid = best + rng.randint(1, 1 + a.markup)
        return min(v.funds, max(offer, bid))
    if (
        v.week == v.last_week
        or v.strikes == v.strike_limit - 1
        or v.points[v.p] >= v.goal
    ):
        return offer
    if max(v.points[q] for q in order(v.p + 1)[:3]) >= v.goal and rng.random() < a.risk:
        return max(0, offer - 3)
    if a.rent < 1 and rng.random() < a.bluff:
        return round(offer * a.rent)
    return min(v.funds, offer + int(a.rent > 1 and sum(offers) <= due))
