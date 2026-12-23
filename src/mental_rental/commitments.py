"""Simultaneous private top-ups. Decisions see public pledges, never other ballots."""

from .lease import at_risk, ballot_limit, carries
from .profiles import weights
from .social import adaptive, smart, persona, trust

from dataclasses import dataclass
from .model import Data, Rules, State, digest, integer


@dataclass(frozen=True)
class Choice:
    promise: int
    promised_total: int
    gap: int
    eviction_risk: bool
    saving_for_item: bool
    coin: int


def decide(strategy: str, v: Choice) -> tuple[int, str]:
    if not v.promise:
        return 0, "No pledge"
    if strategy == "coin":
        return v.coin * v.promise, "Seeded coin toss"
    if strategy == "redundant":
        return (
            max(0, v.gap - (v.promised_total - v.promise))
            if v.promised_total >= v.gap
            else v.promise,
            "Pay only the gap others have not promised",
        )
    if not v.eviction_risk and (
        strategy == "risk" or (strategy == "save_for_item" and v.saving_for_item)
    ):
        return (
            0,
            "Keep cash for a furnishing"
            if strategy == "save_for_item"
            else "Risk a strike to save cash",
        )
    if strategy not in ("keep", "risk", "save_for_item"):
        raise ValueError("Unknown secret policy")
    return v.promise, "Keep my promise"


def allocate(order: list[str], votes: dict[str, int], gap: int) -> dict[str, int]:
    if set(votes) != set(order):
        raise ValueError("Need every ballot")
    paid = {}
    for p in order:
        paid[p] = min(integer(votes[p]), gap)
        gap -= paid[p]
    return paid


def fair_pledges(order: list[str], gap: int, budgets: dict[str, int]) -> dict[str, int]:
    """Bot offers share the gap equally, rounding up and respecting smaller wallets."""
    if set(order) != set(budgets) or len(set(order)) != len(order):
        raise ValueError("Invalid helper seats")
    left = integer(gap)
    willing = sorted(integer(budgets[p]) for p in order)
    for index, amount in enumerate(willing):
        seats = len(order) - index
        share = (left + seats - 1) // seats
        if amount >= share:
            return {p: min(share, budgets[p]) for p in order}
        left -= amount
    # Nobody burns extra cash if all willing helpers together cannot save the bill.
    return dict.fromkeys(order, 0)


def resolve_votes(
    order: list[str],
    gap: int,
    spare: dict[str, int],
    pledges: dict[str, int],
    votes: dict[str, int],
    cap: int,
) -> Data:
    integer(gap, 1)
    if set(order) != set(spare) or len(set(order)) != len(order):
        raise ValueError("Invalid seats")
    charged = allocate(order, votes, gap)
    honest = allocate(order, pledges, gap)
    for p in order:
        if max(votes[p], pledges[p]) > min(integer(spare[p]), integer(cap, 1)):
            raise ValueError("Pledge or ballot exceeds budget")
    broken = [p for p in order if votes[p] < pledges[p]]
    short = gap - sum(charged.values())
    return dict(
        gap=gap,
        spare=spare,
        pledges=pledges,
        votes=votes,
        charged=charged,
        honest=honest,
        broken=broken,
        short=short,
        avoidable=bool(short and sum(honest.values()) == gap),
    )


def temptation(
    r: Rules, s: State, p: str, view: Choice, short: tuple[str, ...]
) -> bool:
    if not (
        s.layout
        and view.promise
        and not view.eviction_risk
        and view.promised_total - view.promise >= view.gap
    ):
        return False
    return any(q in s.distrust for q in short) or (
        view.saving_for_item and s.month >= r.config["lease_months"] - 2
    )


def strategic_vote(
    r: Rules,
    s: State,
    p: str,
    v: Choice,
    short: tuple[str, ...],
    pledges: dict[str, int] | None = None,
    spare: int = 0,
) -> tuple[int, str]:
    if not v.promise:
        return 0, "No pledge"
    if (profile := weights(r, p)) is not None:
        from .strategy_rent import choose_vote

        if not pledges:
            raise ValueError("Strategy ballot needs the public pledges")
        return choose_vote(r, s, p, v, short, pledges, spare, profile)
    agent = persona(r, p)
    if pledges and adaptive(r, p):
        from .lease_bots import decisive_vote

        if decision := decisive_vote(r, s, p, v, pledges, spare):
            return decision
    if v.eviction_risk:
        if (
            r.scenario.get("risk_spare")
            and v.promised_total - v.promise >= v.gap
            and (
                agent in ("minimum", "leech")
                or v.saving_for_item
                or any(trust(s, p, q) < 0 for q in short)
            )
        ):
            return 0, "The others promised enough even without me. I'll risk it."
        return v.promise, (
            "We have to clear the final bill."
            if carries(r)
            else "One more strike could end the lease."
        )
    if any(trust(s, p, q) > 0 for q in short) and agent != "leech":
        return v.promise, "They helped me earlier. I owe them."
    spare = v.promised_total - v.promise >= v.gap
    saving = v.saving_for_item and s.month < r.config["lease_months"]
    if spare and any(trust(s, p, q) < 0 for q in short):
        return 0, "Someone else can cover them after last time."
    if agent == "minimum" and spare:
        return 0, "The others promised enough."
    if agent == "leech" and (spare or s.strikes == 0):
        return 0, "I’ll risk the gap to keep my cash."
    if saving and (agent == "builder" or (spare and s.month >= 10)):
        return 0, "Keep enough for next month’s furnishing."
    return v.promise, "Keep my word and protect the lease."


def intentions(
    r: Rules, order: list[str], spare: dict[str, int], gap: int
) -> tuple[int, dict[str, str], dict[str, int]]:
    cfg = r.scenario["secret"]
    cap = ballot_limit(r, gap)
    strategies = {
        p: cfg["policies"][r.scenario.get("agents", {}).get(p, "cooperative")]
        for p in order
    }
    pledges = {
        p: 0 if strategies[p] == "refuse" else min(gap, cap, spare[p]) for p in order
    }
    if r.scenario.get("table", {}).get("open_rescue"):
        cap = min(cap, gap)
        pledges = fair_pledges(order, gap, pledges)
    return cap, strategies, pledges


def ballot(
    r: Rules, s: State, spare: dict[str, int], gap: int, short: tuple[str, ...] = ()
) -> Data:
    cfg = r.scenario["secret"]
    i = (s.month - 1) % len(s.order)
    order = s.order[i:] + s.order[:i]
    cap, strategies, pledges = intentions(r, order, spare, gap)
    votes = {}
    reasons = {}
    for p in order:
        saving = any(
            r.cards[k].rooms
            and r.cards[k].vp
            and spare[p] - pledges[p] < r.cards[k].price <= spare[p]
            for k in s.players[p].hand
        )
        coin = int(digest(["topup-v1", s.streams.seed, s.month, p]), 16) % 2
        view = Choice(
            pledges[p],
            sum(pledges.values()),
            gap,
            at_risk(r, s.month, s.strikes, gap),
            saving,
            coin,
        )
        if smart(r, p):
            votes[p], reasons[p] = strategic_vote(
                r, s, p, view, short, pledges, spare[p]
            )
            continue
        votes[p], reasons[p] = decide(strategies[p], view)
        if r.scenario.get("agents", {}).get(
            p, "cooperative"
        ) == "cooperative" and temptation(r, s, p, view, short):
            votes[p], reasons[p] = (
                0,
                "Others pledged enough. "
                + (
                    "I won’t cover a past betrayer."
                    if any(q in s.distrust for q in short)
                    else "I want one last furnishing."
                ),
            )
    if cfg.get("restore", {}).get("month") == s.month:
        p = cfg["restore"]["player"]
        votes[p] = pledges[p]
        reasons[p] = "Single pledge restored"
    if cfg["honour"]:
        votes = pledges.copy()
        reasons = dict.fromkeys(order, "Honour control")
    return dict(
        resolve_votes(order, gap, spare, pledges, votes, cap),
        reasons=reasons,
        month=s.month,
    )
