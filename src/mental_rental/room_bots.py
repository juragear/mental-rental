"""Only public room holdings, balances, action counts and the actor's legal choices."""

from dataclasses import replace
from .territory import Action, Key, control, keys, adjacent, extra, shift_bonus
from .powers import utility_ops
from .jobs import contract, tactic
from .powers import available
from .social import smart, trust
from .profiles import weights
from .strategy import utility
from .model import Rules, State


def placement_value(r: Rules, s: State, p: str, a: Action) -> int:
    items = {k: v for k, v in s.installed.items() if k not in a.returns}
    items[a.card] = (p, a.room)
    after = replace(s, installed=items)
    points = sum(
        r.cards[k].vp + extra(r, after, k) for k, (q, _) in items.items() if q == p
    )
    cfg = r.scenario["territory"]
    gain = control(r, after, a.room) == p and control(r, s, a.room) != p
    near = cfg["adjacent"] and adjacent(s, a.room, s.players[p].room)
    if "powers" in r.scenario and r.cards[a.card].category == "Amenity":
        points += min(3, (r.config["lease_months"] - s.month + 2) // 3)
    return int(
        4 * points - r.cards[a.card].price + bool(cfg["keys"]) * gain * (3 + near)
    )


def raid(r: Rules, s: State, p: str, options: list[Action]) -> Action | None:
    if not r.scenario["territory"].get("raids"):
        return None
    agent = r.scenario.get("agents", {}).get(p)
    if agent in ("solo", "random", "hoarder"):
        return None
    budget = s.players[p].cash - s.players[p].rent - r.config["challenge_surcharge"]
    viable = [
        a
        for a in options
        if a.mode == "challenge" and not a.approvals and r.cards[a.card].price <= budget
    ]
    for a in sorted(viable, key=lambda a: placement_value(r, s, p, a), reverse=True):
        victim = next(k for k in a.returns if s.installed[k][0] != p)
        q = s.installed[victim][0]
        if (
            q in s.distrust
            or r.cards[victim].vp >= 3
            or r.cards[a.card].slots > r.rooms[a.room].slots // 2
        ):
            return a
    return None


def encore(r: Rules, s: State, p: str, options: list[Action]) -> Action | None:
    for a in options:
        if a.kind != "Event" or a.approvals:
            continue
        key, _ = negotiate_key(r, s, p, a)
        if key and key.room == "R06":
            return a
    return None


def position(
    r: Rules, s: State, p: str, options: list[Action], chosen: Action, why: str
) -> tuple[Action, str]:
    if (
        "powers" in r.scenario
        and chosen.kind == "Draw"
        and r.scenario.get("agents", {}).get(p) not in ("random", "hoarder")
    ):
        event = next(
            (a for a in options if a.kind == "Draw" and a.mode == "opportunities"), None
        )
        if event and (
            utility_ops(r, s, p) & {"study", "recipe", "cabinet"}
            or not any(r.cards[k].goal for k in s.players[p].hand)
        ):
            return event, "Draw for an event or goal"
    if (
        chosen.kind != "Play"
        or chosen.returns
        or r.scenario.get("agents", {}).get(p) == "random"
    ):
        return chosen, why
    candidates = [
        a
        for a in options
        if a.kind == "Play"
        and not a.approvals
        and not a.returns
        and r.cards[a.card].price <= r.cards[chosen.card].price
    ]
    best = max(candidates, key=lambda a: placement_value(r, s, p, a))
    return (
        (best, "Prefer points and control within budget")
        if best != chosen
        else (chosen, why)
    )


def share_price(r: Rules, s: State, p: str, k: Key, surplus: int) -> int:
    """Key holder values their own missed shift and the guest's public request."""
    q = k.owner
    owner = s.players[q]
    policy = tactic(r, q)
    if policy == "toll":
        return max(1, surplus - 1)
    if policy == "open":
        return 1
    relationship = trust(s, q, p)
    short = owner.cash < owner.rent
    if relationship < 0 and not short:
        return -1
    reserve = shift_bonus(r, s, k.room) if s.actions[q] and short else 0
    # A fresh contract preserves an action. Both parties can bargain over its full value.
    price = surplus // 2 + int(short) + int(relationship < 0) - int(relationship > 0)
    return max(1, price, reserve)


def quote(r: Rules, s: State, p: str, k: Key, premium: bool, surplus: int = 0) -> int:
    """Controller's answer uses the public request and personal relationships."""
    q = k.owner
    owner = s.players[q]
    policy = tactic(r, q)
    if policy == "lockout" or q == r.scenario.get("no_deal_seat"):
        return -1
    if r.scenario.get("table", {}).get("room_income"):
        return share_price(r, s, p, k, surplus)
    cap = r.scenario["jobs"]["max_fee"]
    if policy == "toll":
        return int(cap)
    if policy == "open":
        return 1
    if s.actions[q] and owner.cash < owner.rent and not premium:
        return -1
    if trust(s, q, p) < 0 and owner.cash >= owner.rent:
        return -1
    price = 1 + int(premium or (s.actions[q] > 0 and trust(s, q, p) <= 0))
    return int(min(cap, price))


def job_value(r: Rules, s: State, p: str, k: Key, a: Action) -> float:
    if contract(r, a.kind, a.card):
        if (
            r.scenario.get("table", {}).get("room_income")
            and r.scenario["household"]["event_tokens"][r.cards[a.card].id] == 0
        ):
            return float(r.cards[a.card].effect["amount"])
        return float(
            r.cards[a.card].effect["amount"] - r.config["work_wage"] + k.reward
        )
    deck = r.scenario["jobs"]["shifts"][k.room]["draw"]
    draw_value = 0.0
    if (
        deck
        and available(s, deck)
        and (s.month < r.config["lease_months"] or s.actions[p] > 1)
    ):
        draw_value = 3.5 if deck == "opportunities" else 2.5
    return k.reward + draw_value


def first_bid(r: Rules, s: State, p: str, k: Key, worth: float) -> int:
    if not r.scenario.get("table", {}).get("room_income"):
        return 1
    owner = s.players[k.owner]
    help_owner = owner.cash < owner.rent and trust(s, p, k.owner) > 0
    bid = int(worth) // 3 + int(help_owner)
    if w := weights(r, p):
        bid = round(
            utility(
                w,
                trade=worth / 3,
                trust=float(help_owner),
                competition=-0.30 * int(not help_owner),
            )
        )
    return min(int(worth) - 1, max(1, bid))


def bargain(
    r: Rules, s: State, p: str, a: Action, offers: list[Key]
) -> tuple[Key | None, list[str]]:
    shifts = r.scenario["jobs"]["shifts"]
    premium = bool(contract(r, a.kind, a.card))
    if tactic(r, p) == "regular" and a.kind == "Work":
        return None, []
    # Compare the best private alternative with what a guest might pay.
    choices = []
    for k in offers:
        if p == r.scenario.get("no_deal_seat") and k.owner != p:
            continue
        if k.room in shifts:
            if k.fee:
                continue
            worth = job_value(r, s, p, k, a)
            if k.owner != p:
                if worth <= 1:
                    continue
                k = replace(k, fee=first_bid(r, s, p, k, worth))
        else:
            worth = float(key_value(k, True)[0])
        if worth > 0:
            choices.append((worth - k.fee, k))
    if "elegant" in r.scenario and choices:
        # Rotate equally good rooms instead of always picking the kitchen by ID.
        i = (s.month + s.round + s.order.index(p)) % len(choices)
        choices = choices[i:] + choices[:i]
    choices.sort(key=lambda item: (item[0], item[1].owner == p), reverse=True)
    fallback = max((v for v, k in choices if k.owner == p), default=0)
    lines: list[str] = []
    for value, k in choices:
        if k.room not in shifts:
            old, reply = ordinary(r, s, p, a, [k])
            lines.extend(reply)
            if old:
                return old, lines
            continue
        name = r.cards[a.card].name if premium else shifts[k.room]["name"]
        room = r.rooms[k.room].name
        if k.owner == p:
            return k, lines + [f"I’ll use my {room} for {name}."]
        q = k.owner
        fee = quote(r, s, p, k, premium, int(value + k.fee))
        lines.append(f"{q}, ${k.fee} to use the {room} for {name}?")
        if fee < 0:
            lines.append(f"{q} refused access to the {room}.")
            continue
        fee = max(fee, k.fee)
        if fee > k.fee:
            lines.append(f"{q} countered at ${fee}.")
            if value + k.fee - fee <= fallback:
                lines.append("I’ll pass.")
                continue
        lines.append(f"Deal. I pay {q} ${fee}.")
        return replace(k, fee=fee), lines
    return None, lines


def negotiate_key(
    r: Rules, s: State, p: str, a: Action
) -> tuple[Key | None, list[str]]:
    offers = keys(r, s, p, a)
    if "jobs" in r.scenario and (a.kind == "Work" or contract(r, a.kind, a.card)):
        return bargain(r, s, p, a, offers)
    return ordinary(r, s, p, a, offers)


def ordinary(
    r: Rules, s: State, p: str, a: Action, offers: list[Key]
) -> tuple[Key | None, list[str]]:
    agents = r.scenario.get("agents", {})
    powers = r.scenario.get("powers", {}).get("rooms", {})
    lines: list[str] = []
    for k in sorted(offers, key=lambda k: key_value(k, bool(powers)), reverse=True):
        name = r.rooms[k.room].name
        if powers:
            name += " · " + powers[k.room]["name"]
        if (
            smart(r, p)
            and s.month == r.config["lease_months"]
            and s.actions[p] == 1
            and k.reward <= k.fee
            and k.room in ("R02", "R09", "R07")
        ):
            continue
        if k.owner == p:
            lines.append(
                f"I’ll use my {name}."
                if powers
                else f"I’ll use my {name} for ${k.reward}."
            )
            return k, lines
        if agents.get(p) in ("solo", "random") or agents.get(k.owner) in (
            "solo",
            "random",
        ):
            continue
        owner = s.players[k.owner]
        if (
            smart(r, k.owner)
            and trust(s, k.owner, p) < 0
            and p not in s.distrust
            and owner.cash >= owner.rent
            and k.room != "R07"
        ):
            lines.append(f"{k.owner} turned me down after our last dispute.")
            continue
        if (
            p in s.distrust
            and owner.cash >= owner.rent
            and not (powers and k.room == "R07")
        ):
            lines.append(f"{k.owner} refused me the {name} after my rent bluff.")
            continue
        if s.actions[k.owner] and owner.cash < owner.rent and a.kind == "Work":
            lines.append(f"{k.owner} saved the {name} for their shift.")
            continue
        if powers:
            lines.append(f"I’ll pay {k.owner} ${k.fee} for {name}.")
            return k, lines
        lines.append(
            f"I’ll pay {k.owner} ${k.fee} for the {name} and keep ${k.reward - k.fee}."
        )
        return k, lines
    return None, lines


def key_value(k: Key, powers: bool) -> tuple[int, bool]:
    value = (
        {"R06": 5, "R07": 3, "R08": 2, "R02": 2, "R03": 2, "R09": 2}.get(k.room, 0)
        if powers
        else 0
    )
    return k.reward - k.fee + value, k.fee == 0
