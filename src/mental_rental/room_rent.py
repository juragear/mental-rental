"""Room trial v1. Public cash and promises, then independent, sealed dollar bids."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Bill:
    rent: int
    promises: dict[str, int]
    bids: dict[str, int]
    paid: dict[str, int]
    short: int


def _validate(order: list[str], cash: dict[str, int], rent: int) -> None:
    if (
        len(order) not in (2, 3, 4)
        or set(order) != cash.keys()
        or len(cash) != len(order)
    ):
        raise ValueError("Need two to four distinct housemates and their balances")
    if type(rent) is not int or rent <= 0:
        raise ValueError("Expected positive rent")
    if any(type(n) is not int or n < 0 for n in cash.values()):
        raise ValueError("Expected nonnegative whole dollars")


def resolve(
    order: list[str],
    cash: dict[str, int],
    rent: int,
    promises: dict[str, int],
    bids: dict[str, int],
) -> Bill:
    """Validate the whole reveal before collecting clockwise. Return excess."""
    _validate(order, cash, rent)
    for amounts in (promises, bids):
        if amounts.keys() != cash.keys() or any(
            type(n) is not int or not 0 <= n <= cash[p] for p, n in amounts.items()
        ):
            raise ValueError("Expected one affordable amount per housemate")
    remaining = rent
    paid = {}
    for p in order:
        paid[p] = min(bids[p], remaining)
        remaining -= paid[p]
    return Bill(rent, promises.copy(), bids.copy(), paid, remaining)


def _pitch(
    order: list[str], cash: dict[str, int], rent: int, history: list[Bill]
) -> dict[str, int]:
    """Bots propose equal shares, then ask those with cash to cover gaps.

    Those who paid less last time are asked first, with spare cash breaking ties.
    This is an opening convention, never a minimum enforced by the rules.
    """
    base, odd = divmod(rent, len(order))
    plan = {p: min(cash[p], base + (i < odd)) for i, p in enumerate(order)}
    missing = rent - sum(plan.values())
    last = history[-1].paid if history else {}
    for p in sorted(order, key=lambda q: (last.get(q, 0), plan[q] - cash[q])):
        extra = min(cash[p] - plan[p], missing)
        plan[p] += extra
        missing -= extra
    return plan


def propose_even_total(
    order: list[str], cash: dict[str, int], rent: int, history: list[Bill]
) -> dict[str, int]:
    """A bot proposal to catch up using public payment history, not an obligation."""
    previous = {p: sum(b.paid[p] for b in history) for p in order}
    plan = dict.fromkeys(order, 0)
    for _ in range(min(rent, sum(cash.values()))):
        candidates = [p for p in order if plan[p] < cash[p]]
        q = min(candidates, key=lambda p: previous[p] + plan[p])
        plan[q] += 1
    return plan


def _backup(history: list[Bill], plan: dict[str, int], strikes: int) -> dict[str, int]:
    """Estimate repeat shortfalls only from failed bills and public payments."""
    risk = dict.fromkeys(plan, 0)
    if not strikes:
        return risk
    for past in history if strikes == 2 else history[-3:]:
        if past.short:
            for p in plan:
                miss = past.promises[p] - past.paid[p]
                risk[p] = min(plan[p], max(risk[p], miss))
    return risk


def _bid(
    p: str,
    style: str,
    tactic: str,
    cash: dict[str, int],
    rent: int,
    strikes: int,
    plan: dict[str, int],
    risk: dict[str, int],
) -> int:
    pledge = plan[p]
    if tactic == "honest":
        return pledge
    if tactic in ("freeride", "refuse") or sum(cash.values()) < rent:
        return 0
    if tactic in ("opportunistic", "combo") and not strikes:
        return 0
    if tactic == "shave":
        return max(0, pledge - 1)
    # Provide insurance for observed missed promises. With two strikes,
    # the estimate tracks the entire public history instead of three months.
    if strikes:
        return min(cash[p], pledge + sum(risk.values()) - risk[p])
    # Gamble on richer players providing cover when paying would leave
    # too little to buy a cheap furnishing or when asked to pay extra.
    spare = {q: cash[q] - n for q, n in plan.items()}
    if style == "opportunist" and spare[p] < 2 and max(spare.values()) >= 2:
        return max(0, pledge - 2)
    if style == "controller" and 4 * pledge > rent and max(spare.values()) >= 2:
        return max(0, pledge - 1)
    return pledge


def settle(
    order: list[str],
    cash: dict[str, int],
    rent: int,
    strikes: int,
    month: int,
    styles: dict[str, str],
    history: list[Bill],
    tactic: dict[str, str],
    catch_up: bool = False,
) -> Bill:
    _validate(order, cash, rent)
    if strikes not in (0, 1, 2) or not 1 <= month <= 12:
        raise ValueError("Month or strike count outside live game")
    pitch = propose_even_total if catch_up else _pitch
    plan = pitch(order, cash, rent, history)
    risk = _backup(history, plan, strikes)
    bids = {
        p: _bid(
            p,
            styles.get(p, "balanced"),
            tactic.get(p, "normal"),
            cash,
            rent,
            strikes,
            plan,
            risk,
        )
        for p in order
    }
    return resolve(order, cash, rent, plan, bids)
