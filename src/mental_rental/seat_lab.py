"""Read-only Company diagnostics. All changes live inside disposable research games."""

from dataclasses import dataclass, replace

from .bedroom_access import propose, reveal, secret
from .bedrooms import CAPACITY, SEATS, TARGET, Home, space, stage, start
from .company_run import Table, acting, policy_for
from .model import Data, digest
from .room_rent import propose_even_total, resolve

VERSION = "company-seats-1"
ROTATIONS = ("hands", "moves", "collection", "proposal")
CONTROLS = (
    "standard",
    "no_insurance",
    "no_denial",
    "pay_plan",
    "no_talks",
    "no_market",
    "no_deals",
)


@dataclass(frozen=True)
class Trial:
    arm: str = "standard"
    offset: int = 0

    def __post_init__(self) -> None:
        if type(self.offset) is not int:
            raise ValueError("Use a whole-seat shift")
        if self.arm in ROTATIONS and 1 <= self.offset <= 3:
            return
        if self.arm not in CONTROLS or self.offset:
            raise ValueError("Unknown or unshifted treatment")

    def shift(self, part: str) -> int:
        return self.offset if self.arm == part else 0


def clockwise(k: int) -> tuple[str, ...]:
    return SEATS[k % 4 :] + SEATS[: k % 4]


def opening(s: Home, trial: Trial) -> Home:
    """Internal P1 always moves first. Map participants to external seats for reporting."""
    labels = clockwise(trial.shift("moves") - trial.shift("hands"))
    return replace(
        s, hands={p: s.hands[q].copy() for p, q in zip(SEATS, labels, strict=True)}
    )


def plan_for(s: Home, t: Table, trial: Trial) -> dict[str, int]:
    """Only the priority for odd dollars changes. Promised cover uses the normal order."""
    shift = trial.shift("proposal") - trial.shift("moves")
    if not shift:
        return propose(s, t.h)[1]
    order = clockwise(s.month - 1 + shift)
    plan = propose_even_total(list(order), s.cash, s.rent, [])
    for deal in t.h.deals:
        p, q = deal["seller"], deal["buyer"]
        n = min(deal["price"], plan[p], s.cash[q] - plan[q])
        deal["planned"] = n
        plan[p] -= n
        plan[q] += n
    return plan


def rent_step(s: Home, t: Table, trial: Trial) -> tuple[Home, Data]:
    plan = plan_for(s, t, trial)
    bids = {p: secret(s, p, plan, t.policy.style, t.h) for p in SEATS}
    if trial.arm == "no_insurance":
        bids = {p: min(bids[p], plan[p]) for p in SEATS}
    if trial.arm == "no_denial" and max(s.points.values()) >= TARGET:
        bids = {p: max(bids[p], plan[p]) for p in SEATS}
    if trial.arm == "pay_plan":
        bids = plan.copy()
    reveal(t.h, plan, bids)
    t.h.deals.clear()
    after, bill = stage(s, dict(type="rent", promises=plan, bids=bids))
    shift = trial.shift("collection") - trial.shift("moves")
    if shift:
        order = list(clockwise(s.month - 1 + shift))
        paid = resolve(order, s.cash, s.rent, plan, bids).paid
        if sum(paid.values()) != sum(bill["paid"].values()):
            raise ValueError("Collection order changed total rent")
        bill["paid"] = paid
        # Preserve original seat priority even when internal P1 is a different player.
        after.cash = {p: s.cash[p] - paid[p] for p in SEATS}
        if after.status == "survived":
            after.winner = max(
                clockwise(-trial.shift("moves")),
                key=lambda p: (
                    after.points[p],
                    after.cash[p],
                    CAPACITY - space(after.rooms[p]),
                ),
            )
    if sum(after.cash.values()) != sum(s.cash.values()) - min(
        s.rent, sum(bids.values())
    ):
        raise ValueError("Cash mismatch")
    return after, bill


def terminal(before: Home, after: Home, bill: Data, trial: Trial) -> Data:
    seats = clockwise(-trial.shift("moves"))
    row = dict(month=before.month, strikes=after.strikes, rent=before.rent)
    for i, p in enumerate(seats, 1):
        stats = dict(
            vp=after.points[p],
            pre=before.cash[p],
            bid=bill["bids"][p],
            plan=bill["promises"][p],
            paid=bill["paid"][p],
            cash=after.cash[p],
            slots=CAPACITY - space(after.rooms[p]),
        )
        row.update({f"{k}{i}": v for k, v in stats.items()})
    w = max(
        range(1, 5),
        key=lambda i: tuple(row[f"{x}{i}"] for x in ("vp", "cash", "slots")),
    )
    winner = f"P{w}" if after.status == "survived" else "-"
    if (seats[w - 1] if winner != "-" else "") != after.winner:
        raise ValueError("Winner mismatch")
    return dict(winner=winner, **row)


def play(seed: int, shared: bool, trial: Trial = Trial()) -> Data:
    standard = start(seed, edition="company")
    s = opening(standard, trial)
    policy = policy_for(
        shared, "noaccess" if trial.arm in ("no_talks", "no_deals") else "full", ""
    )
    if trial.arm in ("no_market", "no_deals"):
        policy = replace(policy, style=replace(policy.style, market=False))
    t = Table(policy, None)
    opened = digest([standard.hands, s.deck, s.reserve])
    while True:
        while s.active:
            s = acting(s, t)
        prior_short = sum(t.h.bids_short.values())
        before = s
        s, bill = rent_step(s, t, trial)
        if s.status != "running":
            break
    return dict(
        seed=seed,
        shared=int(shared),
        arm=trial.arm,
        offset=trial.offset,
        opening=opened,
        prior_short=prior_short,
        **terminal(before, s, bill, trial),
    )
