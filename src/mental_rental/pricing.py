"""Estimate the value of keeping a contract using the acting seat's information."""

from .engine import control, eligible, owned
from .jobs import tactic
from .model import Data, Rules, State
from .social import trust
from .territory import shift_bonus


def progress(r: Rules, s: State, p: str, k: str) -> tuple[int, bool]:
    """Steps to a goal, and whether the actor has a matching install in hand."""
    goal = r.cards[k].goal
    hand = [r.cards[i] for i in s.players[p].hand if r.cards[i].rooms]
    if eligible(r, s, p, k):
        return 0, True
    if goal["op"] == "own_items":
        size = goal["slots_each"]
        missing = goal["count"] - sum(r.cards[i].slots == size for i in owned(s, p))
        return missing, any(c.slots == size for c in hand)
    if goal["op"] == "own_item_in_room":
        return 1, any(
            goal["room"] in c.rooms and c.category == goal["type"] for c in hand
        )
    raise ValueError("Unsupported contract goal")


def score_value(r: Rules, s: State, p: str, k: str) -> int:
    turns = (r.config["lease_months"] - s.month) * r.config[
        "rounds_per_month"
    ] + s.actions[p]
    missing, fit = progress(r, s, p, k)
    points = r.cards[k].vp * r.scenario["negotiation"]["vp"]
    if not missing:
        if s.month == r.config["lease_months"]:
            other = max(
                (
                    r.cards[i].vp
                    for i in s.players[p].hand
                    if i != k and r.cards[i].goal and eligible(r, s, p, i)
                ),
                default=0,
            )
            points = max(0, points - other * r.scenario["negotiation"]["vp"])
        return int(points)
    if turns < missing or (not fit and turns == missing):
        return 0
    chance = 85 if fit else 55
    if missing > 1:
        chance -= 15 * (missing - 1)
    if turns <= 3 and not fit:
        chance //= 2
    if tactic(r, p) == "hoard":
        chance = max(chance, 85)
    return int(points * chance // 100)


def job_value(r: Rules, s: State, p: str, k: str, owner: str | None) -> int:
    effect = r.cards[k].effect
    room = effect["room"]
    dynamic = r.scenario.get("table", {}).get("room_income")
    free = r.scenario["household"]["event_tokens"][r.cards[k].id] == 0
    now = room not in s.spent_keys and (
        s.actions[p] > 0 or (dynamic and free and s.active == p and not s.used)
    )
    if not now and s.month == r.config["lease_months"]:
        return 0
    wage = r.config["work_wage"]
    if owner == p:
        shift = r.scenario["jobs"]["shifts"][room]
        alternative = wage + max(0, shift_bonus(r, s, room) + int(bool(shift["draw"])))
        access = 100
    else:
        surplus = effect["amount"] - (0 if free else wage)
        alternative = wage + (max(1, surplus // 2) if dynamic else 2)
        access = 35 if not owner or trust(s, p, owner) < 0 else 65
    if not now:
        access = access * 2 // 3
    if free:
        # The action is still available, but using a key can displace its premium.
        alternative = max(0, alternative - wage)
    gain = max(0, effect["amount"] - alternative)
    return int(gain * r.scenario["negotiation"]["dollar"] * access // 100)


def estimates(r: Rules, s: State, p: str) -> dict[str, Data]:
    if not r.scenario.get("pricing") or r.scenario.get("original_buyer") == p:
        return {}
    result = {}
    for code in r.scenario["jobs"]["contracts"]:
        k = code + "#1"
        owner = control(r, s, r.cards[k].effect["room"])
        # Offered cards are evaluated even before transfer. No rival hand is read.
        score = score_value(r, s, p, k)
        pay = job_value(r, s, p, k, owner)
        if r.scenario.get("balance", {}).get("judgement") and tactic(r, p) in (
            "bank",
            "hoard",
        ):
            pay = 0  # This strategy never cashes in a contract.
        # Either bank it or spend it. Only the more valuable choice counts.
        parts = {"future goal": score, "extra earnings over goal": max(0, pay - score)}
        if k in s.players[p].hand and owner and owner != p and eligible(r, s, owner, k):
            parts["deny ready rival goal"] = r.cards[k].vp * 4
        result[k] = parts
    return result
