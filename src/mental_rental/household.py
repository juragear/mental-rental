"""One rent invoice. Signatures bind the full split and simultaneous side trades."""

from .lease import at_risk, ballot_limit, invoice, record_payment, balance
from .social import smart, trust, persona

from dataclasses import asdict, dataclass, replace
from copy import deepcopy
from collections import Counter
from .model import Rules, State, Data, integer, digest


@dataclass(frozen=True)
class Exchange:
    source: str
    target: str
    asset: str
    amount: int = 1


@dataclass(frozen=True)
class Split:
    state: str
    proposer: str
    shares: tuple[tuple[str, int], ...]
    trades: tuple[Exchange, ...]
    signed: tuple[str, ...]
    revision: str


def balances(r: Rules, s: State) -> dict[str, int]:
    cash = {p: v.cash for p, v in s.players.items()}
    for k, (p, _) in s.installed.items():
        if r.cards[k].effect["op"] == "income":
            cash[p] += r.cards[k].effect["amount"]
    return cash


def propose_rent(
    r: Rules,
    s: State,
    p: str,
    shares: dict[str, int],
    trades: tuple[Exchange, ...] = (),
) -> Split:
    if (
        "household" not in r.scenario
        or s.active
        or s.status != "running"
        or p not in s.players
    ):
        raise ValueError("Outside rent phase")
    if set(shares) != set(s.players):
        raise ValueError("Include every seat")
    cash = balances(r, s)
    for q, n in shares.items():
        cash[q] -= integer(n)
    if sum(shares.values()) > invoice(r, s):
        raise ValueError("Contributions exceed the rent bill")
    seen = set()
    for t in trades:
        if t.source == t.target or t.source not in cash or t.target not in cash:
            raise ValueError("Invalid trade parties")
        if t.asset == "cash":
            cash[t.source] -= integer(t.amount, 1)
        elif (
            t.asset in seen
            or t.asset not in s.players[t.source].hand
            or integer(t.amount) != 1
        ):
            raise ValueError("Invalid hand trade")
        else:
            seen.add(t.asset)
    if min(cash.values()) < 0:
        raise ValueError("Insufficient funds")
    terms = tuple(sorted(shares.items()))
    signature = digest([s.hash(), p, terms, [asdict(t) for t in trades]])
    return Split(s.hash(), p, terms, trades, (p,), signature)


def consent(s: State, offer: Split, p: str) -> Split:
    if offer.state != s.hash() or p in offer.signed or p not in s.players:
        raise ValueError("Stale or duplicate consent")
    return replace(offer, signed=offer.signed + (p,))


def default_rent(r: Rules, s: State, extras: dict[str, int] | None = None) -> Split:
    cfg = r.scenario["household"]
    if not cfg.get("default_split") or s.active or s.status != "running":
        raise ValueError("Default rent unavailable")
    cash = balances(r, s)
    share, remainder = divmod(cfg["rent"], len(cash))
    if remainder:
        raise ValueError("Default rent requires equal whole-dollar shares")
    amounts = {p: min(n, share) for p, n in cash.items()}
    for p, n in (extras or {}).items():
        if p not in cash or integer(n, 1) > cash[p] - amounts[p]:
            raise ValueError("Invalid voluntary contribution")
        if "secret" in r.scenario and n > ballot_limit(r, invoice(r, s)):
            raise ValueError("Voluntary contribution above ballot cap")
        amounts[p] += n
    if sum(amounts.values()) > invoice(r, s):
        raise ValueError("Excess top-up")
    terms = tuple(sorted(amounts.items()))
    return Split(
        s.hash(),
        "landlord",
        terms,
        (),
        tuple(sorted(extras or {})),
        digest([s.hash(), "default", terms]),
    )


def validate_payment(r: Rules, s: State, offer: Split) -> None:
    shares = dict(offer.shares)
    if offer.proposer == "landlord":
        for _, n in offer.shares:
            integer(n)
        first = dict(default_rent(r, s).shares)
        extras = {
            p: shares[p] - first[p] for p in offer.signed if p in first and p in shares
        }
        if offer != default_rent(r, s, extras):
            raise ValueError("Invalid default payment")
        return
    valid = propose_rent(r, s, offer.proposer, shares, offer.trades)
    if replace(offer, signed=valid.signed) != valid or Counter(offer.signed) != Counter(
        s.order
    ):
        raise ValueError("Require fresh unanimous consent")


def rent_arrival(r: Rules, s: State, card: str) -> None:
    """Keep incoming Opportunities face down, including those passed on again."""
    if (
        s.active is None
        and r.scenario.get("table", {}).get("rent_hand")
        and r.cards[card].goal
    ):
        arrivals = s.memory.setdefault("arrivals", [])
        if card not in arrivals:
            arrivals.append(card)


def pay(r: Rules, s: State, offer: Split) -> tuple[State, dict[str, Data]]:
    shares = dict(offer.shares)
    validate_payment(r, s, offer)
    out = deepcopy(s)
    cash = balances(r, s)
    for p, v in out.players.items():
        v.cash = cash[p] - shares[p]
    for t in offer.trades:
        a, b = out.players[t.source], out.players[t.target]
        if t.asset == "cash":
            a.cash -= t.amount
            b.cash += t.amount
        else:
            a.hand.remove(t.asset)
            b.hand.append(t.asset)
            out.memory.get("purchases", {}).get(t.source, {}).pop(t.asset, None)
            rent_arrival(r, out, t.asset)
    due = invoice(r, s)
    short = max(0, due - sum(shares.values()))
    record_payment(r, out, short)
    rows = {
        p: dict(
            month=s.month,
            player=p,
            income=cash[p] - s.players[p].cash,
            paid=shares[p],
            cash=v.cash,
            household_due=due,
            household_short=short,
            agreement=asdict(offer),
        )
        for p, v in out.players.items()
    }
    return out, rows


def cover(shares: dict[str, int], cash: dict[str, int], bill: int) -> dict[str, int]:
    result = shares.copy()
    missing = bill - sum(result.values())
    for q in sorted(cash, key=lambda q: cash[q] - result[q], reverse=True):
        extra = min(missing, cash[q] - result[q])
        result[q] += extra
        missing -= extra
    return result


def willingness(agents: Data, cash: dict[str, int], bill: int) -> dict[str, int]:
    limits = cash.copy()
    for p, n in cash.items():
        if agents.get(p) == "freeloader":
            limits[p] = 0
        if agents.get(p) == "minimum":
            limits[p] = min(n, max(0, bill - (sum(cash.values()) - n)))
    return limits


def rent_message(p: str, kind: str, line: str, offer: Split, bill: int) -> Data:
    return dict(
        actor=p,
        kind=kind,
        line=line,
        shares=dict(offer.shares),
        bill=bill,
        trades=[asdict(t) for t in offer.trades],
        signed=list(offer.signed),
    )


def push_back(
    r: Rules,
    s: State,
    cash: dict[str, int],
    base: dict[str, int],
    plan: dict[str, int],
    payer: str,
    bill: int,
) -> tuple[Split, str] | None:
    # Housemates limit voluntary subsidies to one extra dollar each.
    # The strategic payer prefers contributing to taking an avoidable strike.
    if "extra_limit" not in r.scenario or r.scenario["agents"][payer] != "minimum":
        return None
    fair = cover(base, cash, bill)
    cap = integer(r.scenario["extra_limit"])
    limits = {q: min(cash[q], fair[q] + cap) for q in cash}
    objector = max(cash, key=lambda q: plan[q] - limits[q])
    if plan[objector] <= limits[objector]:
        return None
    new = {q: min(plan[q], limits[q]) for q in plan}
    new[payer] = min(cash[payer], bill - sum(n for q, n in new.items() if q != payer))
    return propose_rent(
        r, s, objector, new
    ), f"My limit is ${new[objector]}. {payer}, can you pay ${new[payer]}?"


def fallback_response(
    r: Rules, s: State, offer: Split, messages: list[Data]
) -> Split | None:
    if not r.scenario.get("use_fallback") or offer.trades:
        return None
    bill = invoice(r, s)
    default = default_rent(r, s)
    base = dict(default.shares)
    cash = balances(r, s)
    limits = willingness(r.scenario.get("agents", {}), cash, bill)
    fair = cover(base, cash, bill)
    avoidable = sum(dict(offer.shares).values()) < sum(fair.values())
    # Decline an uncompensated extra payment if default plus voluntary help is cheaper.
    objector = next(
        (
            p
            for p, n in offer.shares
            if (n > fair[p] or avoidable) and p != offer.proposer
        ),
        None,
    )
    if not objector:
        return None
    messages.append(
        rent_message(
            objector,
            "default",
            "I’ll take the default split. Let’s cover any real shortfall.",
            default,
            bill,
        )
    )
    if "secret" in r.scenario:
        return default  # Extra contributions are decided by simultaneous vote.
    extras = {}
    voluntary = cover(base, {p: max(base[p], n) for p, n in limits.items()}, bill)
    for p, n in voluntary.items():
        if n > base[p]:
            extras[p] = n - base[p]
            default = default_rent(r, s, extras)
            messages.append(
                rent_message(
                    p, "topup", f"I can add ${extras[p]} toward the gap.", default, bill
                )
            )
    return default


def refusal(
    r: Rules, s: State, offer: Split, cash: dict[str, int]
) -> tuple[str, str] | None:
    from .territory import slots

    if not offer.trades:
        return None
    trade = offer.trades[0]
    for q, n in offer.shares:
        extra = n - s.players[q].rent
        if extra <= 0 or not smart(r, q):
            continue
        if at_risk(
            r,
            s.month,
            s.strikes,
            balance(s) + sum(max(0, v.rent - cash[p]) for p, v in s.players.items()),
        ) and sum(cash.values()) >= invoice(r, s):
            continue
        c = r.cards[trade.asset]
        fit = any(
            r.rooms[x].slots - sum(slots(r, s, x).values()) >= c.slots
            and (r.rooms[x].tag != "Bedroom" or s.players[q].room == x)
            for x in c.rooms
        )
        usable = (
            fit
            and q == trade.target
            and s.month < r.config["lease_months"]
            and sum(a == q for a, _ in s.installed.values())
            < r.config["ownership_tokens_per_player"]
        )
        value = max(1, c.vp) if usable else 0
        relation = trust(s, q, trade.source)
        patience = int(persona(r, q) == "cooperative" or s.strikes > 0)
        if extra > value + patience + relation or (cash[q] - n < 1 and extra > 1):
            if relation < 0:
                return q, "After last time, I’m not covering that much. Let’s vote."
            return q, f"Another ${extra} is too much for me. Let’s use the default."
    return None


def pitch_help(
    r: Rules,
    s: State,
    cash: dict[str, int],
    plan: dict[str, int],
    base: dict[str, int],
    bill: int,
) -> tuple[Split, str, str]:
    short = min(cash, key=lambda p: cash[p])
    helper = max(cash, key=lambda p: plan[p] - base[p])
    extra = plan[helper] - base[helper]
    cards = [k for k in s.players[short].hand if r.cards[k].rooms]
    trades: tuple[Exchange, ...] = ()
    text = f"{helper}, could you cover another ${extra}?"
    funded = sum(plan.values()) >= bill
    if (
        cards
        and tradable(r, short, helper)
        and (funded or not r.scenario.get("balance", {}).get("forecast"))
    ):
        k = min(cards, key=lambda i: r.cards[i].vp)
        trades = (Exchange(short, helper, k),)
        text += f" I’ll give you my {r.cards[k].name.lower()}."
    offer = propose_rent(r, s, short, plan, trades)
    return offer, short, text


def opening_plan(
    r: Rules, s: State, cash: dict[str, int], first: str, bill: int
) -> tuple[Split, dict[str, int], list[Data]]:
    share = r.scenario["household"]["rent"] // len(cash)
    base = {p: min(n, share) for p, n in cash.items()}
    offer = propose_rent(r, s, first, base)
    line = f"Rent is ${bill}. Equal shares if we can?"
    if balance(s):
        line = f"Rent is ${bill} including ${balance(s)} unpaid. Who can help?"
    return offer, base, [rent_message(first, "proposal", line, offer, bill)]


def public_plan(r: Rules, s: State) -> tuple[Split, list[Data]]:
    cash = balances(r, s)
    bill = invoice(r, s)
    first = s.order[(s.month - 1) % len(s.order)]
    offer, base, messages = opening_plan(r, s, cash, first, bill)
    if balance(s) and sum(base.values()) == bill - balance(s):
        return default_rent(r, s), messages

    def log(p: str, kind: str, line: str) -> None:
        messages.append(rent_message(p, kind, line, offer, bill))

    limits = willingness(r.scenario.get("agents", {}), cash, bill)
    plan = cover({p: min(base[p], limits[p]) for p in cash}, limits, bill)
    holdouts = [p for p in cash if limits[p] < cash[p]]
    if holdouts and plan != base:
        offer = propose_rent(r, s, holdouts[0], plan)
        log(
            holdouts[0],
            "counter",
            f"I’ll pay ${plan[holdouts[0]]}. Can you cover the rest?",
        )
        reply = push_back(r, s, cash, base, plan, holdouts[0], bill)
        if reply:
            offer, line = reply
            plan = dict(offer.shares)
            log(offer.proposer, "counter", line)
    elif plan != base:
        offer, short, text = pitch_help(r, s, cash, plan, base, bill)
        log(short, "counter", text)
    if "planner" in r.scenario and (no := refusal(r, s, offer, cash)):
        base_offer = default_rent(r, s)
        messages.append(rent_message(no[0], "default", no[1], base_offer, bill))
        return base_offer, messages
    fallback = fallback_response(r, s, offer, messages)
    if fallback:
        return fallback, messages
    if "secret" in r.scenario and not offer.trades and sum(base.values()) < bill:
        # Bots won't sign an uncompensated shortfall away before a secret vote.
        objector = next((q for q, n in plan.items() if n > base[q]), first)
        default = default_rent(r, s)
        line = "Let's use the default and vote on the gap."
        messages.append(rent_message(objector, "default", line, default, bill))
        return default, messages
    for p in s.order:
        if p in offer.signed:
            continue
        if plan[p] > cash[p]:
            raise ValueError("Unaffordable share")
        offer = consent(s, offer, p)
        text = (
            f"I can cover ${plan[p]}." if plan[p] else "I’m putting in zero this month."
        )
        if plan[p] > base[p]:
            text = f"I’ll stretch to ${plan[p]} to keep the lease."
        log(p, "accept", text)
    return offer, messages


def tradable(r: Rules, short: str, helper: str) -> bool:
    return short != helper and r.scenario.get("no_deal_seat") not in (short, helper)


def rent_talk(r: Rules, s: State) -> tuple[Split, list[Data]]:
    from .commitments import ballot

    proposal, messages = public_plan(r, s)
    if "secret" not in r.scenario or proposal.proposer != "landlord":
        return proposal, messages
    base = default_rent(r, s)
    shares = dict(base.shares)
    bill = invoice(r, s)
    gap = bill - sum(shares.values())
    if not gap:
        return proposal, messages
    spare = {p: n - shares[p] for p, n in balances(r, s).items()}
    result = ballot(
        r, s, spare, gap, tuple(p for p, v in shares.items() if v < s.players[p].rent)
    )
    messages = [
        m
        for m in messages
        if m["kind"] in ("proposal", "default")
        or ("planner" in r.scenario and m["kind"] == "counter" and m["trades"])
    ]
    first = s.order[(s.month - 1) % len(s.order)]
    for p, n in result["pledges"].items():
        if spare[p]:
            text = (
                f"I promise ${n} toward the gap." if n else "I’m sitting this one out."
            )
            messages.append(rent_message(p, "pledge", text, base, bill))
    lock = rent_message(
        first,
        "sealed",
        f"We’re ${gap} short. Everyone lock in your contribution.",
        base,
        bill,
    )
    messages.append(dict(lock, pledges=result["pledges"], gap=gap))
    payment = default_rent(r, s, {p: n for p, n in result["charged"].items() if n})
    names = ", ".join(result["broken"])
    text = f"Broken promises from {names}." if names else "No broken promises."
    reveal = rent_message(first, "reveal", text, payment, bill)
    messages.append(dict(reveal, **result))
    return payment, messages
