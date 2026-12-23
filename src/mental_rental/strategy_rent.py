"""Project sealed contributions from promises, public accounts and one hand."""

from dataclasses import replace

from .commitments import Choice, allocate
from .engine import goal_options, ranking
from .household import balances
from .lease import ballot_limit, carries
from .lease_bots import expected_help
from .model import Rules, State
from .social import trust
from .bluffing import plan_vote
from .strategy import utility


def scenarios(
    s: State, p: str, pledges: dict[str, int], danger: bool
) -> list[tuple[float, dict[str, int]]]:
    """Start by trusting promises. Price a repeat betrayal after a public breach."""
    cases = [(1.0, pledges)]
    record = s.memory.get("record", {})
    for q, amount in pledges.items():
        if q == p or not amount or not record.get(q, (0, 0, 0))[1]:
            continue
        keep = expected_help(s, p, q, 100, danger) / 100
        cases = [
            (prob * chance, {**offers, q: vote})
            for prob, offers in cases
            for chance, vote in ((keep, amount), (1 - keep, 0))
        ]
    return cases


def projection(
    r: Rules, s: State, p: str, charged: dict[str, int], covered: bool
) -> tuple[int, bool | None]:
    """Only my claim can be forecast. Use public scores for every rival."""
    wallets = balances(r, s)
    players = {
        q: replace(
            v,
            cash=max(0, wallets[q] - v.rent) - charged[q],
            hand=v.hand.copy() if q == p else [],
        )
        for q, v in s.players.items()
    }
    paid = replace(s, players=players)
    goals = goal_options(r, paid, p) if covered else []
    gain = 0
    if goals:
        goal = max(goals, key=lambda k: r.cards[k].vp)
        players[p].hand.remove(goal)
        players[p].banked = [*players[p].banked, goal]
        gain = r.cards[goal].vp
    ranks = {q: ranking(r, paid, q) for q in s.order}
    top = max(ranks.values())
    if s.month == r.config["lease_months"] or (
        covered and top[0] >= r.config["victory_target"]
    ):
        return gain, ranks[p] == top
    return gain, None


def value(
    r: Rules,
    s: State,
    p: str,
    v: Choice,
    profile: dict[str, float],
    charges: dict[str, int],
    reputation: float,
) -> float:
    covered = sum(charges.values()) == v.gap
    if v.eviction_risk and not covered:
        return -100.0
    gain, win = projection(r, s, p, charges, covered)
    if win is not None:
        return 25.0 if win else -25.0
    cost = charges[p]
    return utility(
        profile,
        progress=gain,
        cash=-0.2 * cost,
        options=-0.4 if v.saving_for_item and cost >= v.promise else 0,
        competition=0.08 * (sum(charges.values()) - cost),
        trust=reputation,
        safety=(0.85 + 0.65 * s.strikes) if covered else 0,
    )


def reason(r: Rules, s: State, p: str, v: Choice, amount: int) -> str:
    if amount > v.promise:
        return "I'll back us up in case someone breaks their word again."
    if amount == v.promise:
        return "I'm keeping my pledge."
    if v.promised_total - v.promise + amount >= v.gap:
        return "I can keep more cash if the others pay what they promised."
    if s.month < r.config["lease_months"] and any(
        ranking(r, s, q)[0] >= r.config["victory_target"] for q in s.order if q != p
    ):
        if carries(r):
            return "I'll carry the gap to keep a rival from finishing now."
        return "I'll risk a strike to keep a rival from finishing now."
    if carries(r):
        return "I'll keep the cash and risk a bigger bill next month."
    return "I'll keep the cash and risk a strike."


def choose_vote(
    r: Rules,
    s: State,
    p: str,
    v: Choice,
    short: tuple[str, ...],
    pledges: dict[str, int],
    spare: int,
    profile: dict[str, float],
) -> tuple[int, str]:
    """Price the charge after clockwise refunds, never the unspent ballot."""
    limit = min(spare, v.gap, ballot_limit(r, v.gap))
    if v.promised_total - v.promise + limit < v.gap:
        return 0, "Even my full contribution wouldn't close the gap."
    first = (s.month - 1) % len(s.order)
    order = s.order[first:] + s.order[:first]
    cases = scenarios(s, p, pledges, v.eviction_risk)
    goodwill = sum(trust(s, p, q) for q in short)
    honour = 0.25 + 0.16 * max(-2, min(2, goodwill))
    prices = []
    for amount in range(limit + 1):
        reputation = honour if amount >= v.promise else 0.0
        total = 0.0
        for chance, offers in cases:
            charges = allocate(order, {**offers, p: amount}, v.gap)
            total += chance * value(r, s, p, v, profile, charges, reputation)
        prices.append((total, amount == v.promise, -amount))
    _, _, negative = max(prices)
    return plan_vote(
        r,
        s,
        p,
        -negative,
        v.promise,
        v.eviction_risk,
        reason(r, s, p, v, -negative),
        spare,
    )
