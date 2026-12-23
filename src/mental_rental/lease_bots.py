"""Estimates for the next rent vote based on the public lease history."""

from dataclasses import replace

from .commitments import Choice, allocate, fair_pledges
from .engine import goal_options, score
from .lease import at_risk, ballot_limit, carries
from .model import Rules, State
from .social import persona, trust


def expected_help(s: State, p: str, q: str, spare: int, danger: bool) -> int:
    """Discount spare cash by past help and broken promises, not hidden strategy."""
    record = s.memory.get("record", {})
    helped, broke, _ = record.get(q, (0, 0, 0))
    relation = trust(s, p, q)
    confidence = 1 + helped + int(relation > 0) + s.strikes
    doubts = 1 + 2 * broke + int(relation < 0)
    if s.players[p].cash < s.players[p].rent:
        # My own public track record affects what I can ask from others.
        repaid, broken, short = record.get(p, (0, 0, 0))
        confidence += max(0, repaid - short)
        doubts += broken + max(0, short - repaid - 1)
    if danger:
        # Expect more help on the last strike, but a known holdout may still balk.
        confidence += 1
    total = confidence + doubts
    return int((spare * confidence + total // 2) // total)


def projected_cover(r: Rules, s: State, p: str, gap: int) -> tuple[int, int]:
    """Estimate cover and personal charge before rent, after projected income."""
    if not gap:
        return 0, 0
    danger = at_risk(r, s.month, s.strikes, gap)
    agent = persona(r, p)
    budgets = {}
    for q, player in s.players.items():
        spare = min(ballot_limit(r, gap), max(0, player.cash - player.rent))
        if not spare:
            budgets[q] = 0
        elif q != p:
            budgets[q] = expected_help(s, p, q, spare, danger)
        elif agent == "freeloader" or (
            agent == "leech" and not s.strikes and not danger
        ):
            budgets[q] = 0
        else:
            budgets[q] = spare
    capacity = sum(budgets.values())
    if capacity < gap:
        return capacity, 0
    first = (s.month - 1) % len(s.order)
    order = s.order[first:] + s.order[:first]
    offers = fair_pledges(order, gap, budgets)
    if (
        agent in ("minimum", "leech")
        and sum(offers.values()) - offers[p] >= gap
        and not danger
    ):
        offers[p] = 0
    return gap, allocate(order, offers, gap)[p]


def decisive_vote(
    r: Rules, s: State, p: str, v: Choice, pledges: dict[str, int], spare: int
) -> tuple[int, str] | None:
    """Only public pledges are known. No other player's vote or cards are read."""
    if v.eviction_risk and not r.scenario.get("risk_spare"):
        record = s.memory.get("record", {})
        credible = sum(
            n for q, n in pledges.items() if q != p and not record.get(q, (0, 0, 0))[1]
        )
        rescue = min(spare, v.gap - credible)
        if rescue > v.promise:
            return (
                rescue,
                "Someone broke a promise before. I'll cover the risk of eviction.",
            )
    if v.eviction_risk or v.promised_total - v.promise >= v.gap:
        return None
    me = s.players[p]
    paid = replace(s, players={**s.players, p: replace(me, cash=spare - v.promise)})
    goal = max((r.cards[k].vp for k in goal_options(r, paid, p)), default=0)
    mine = score(r, s, p) + goal
    rival = max(score(r, s, q) for q in s.order if q != p)
    target = r.config["victory_target"]
    if mine >= rival and (
        mine >= target or (goal and s.month == r.config["lease_months"])
    ):
        return v.promise, "I need paid rent to score or finish ahead."
    if rival >= target and rival > mine and s.month < r.config["lease_months"]:
        return (
            0,
            "A rival can finish ahead. I'll risk carrying the gap."
            if carries(r)
            else "A rival can finish ahead. I'll risk a strike for another month.",
        )
    return None
