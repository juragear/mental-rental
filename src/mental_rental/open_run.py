"""Versioned, replayable Open House tables. The bot proposal is never a rent floor."""

from collections import Counter
from dataclasses import asdict
from .model import Data, Rules, State
from .card_trial import card_trial
from .decor_trial import active_decor
from .finished_rooms import Design, board, deal
from .open_house import DESIGN, VERSION, prepare_house, inspect_house, free
from .open_market import market
from .open_policy import turn
from .room_rent import Bill, propose_even_total

TACTICS = (
    "normal",
    "hold",
    "combo",
    "solo",
    "broker",
    "planner",
    "host",
    "grudge",
    "spoiler",
    "bluff",
    "anchor",
    "honest",
    "refuse",
    "opportunistic",
)


def promise(s: State, rent: int, past: list[Bill]) -> dict[str, int]:
    offset = (s.month - 1) % 4
    order = s.order[offset:] + s.order[:offset]
    cash = {p: v.cash for p, v in s.players.items()}
    plan = propose_even_total(order, cash, rent, past)
    for p, q, amount in s.memory.get("cover", []):
        paid = min(amount, plan[q], cash[p] - plan[p])
        plan[p] += paid
        plan[q] -= paid
    return plan


def bid(
    s: State,
    p: str,
    plan: dict[str, int],
    rent: int,
    points: dict[str, int],
    d: Design,
    style: str,
    tactic: str,
    past: list[Bill],
) -> int:
    wallet = s.players[p].cash
    pledge = plan[p]
    if tactic == "refuse" or sum(v.cash for v in s.players.values()) < rent:
        return 0
    if tactic == "honest":
        return pledge
    if tactic in ("combo", "opportunistic") and not s.strikes and s.month < 12:
        return 0
    danger = s.month == 12 or s.strikes == 2
    winning = points[p] >= d.target and points[p] == max(points.values())
    risk = sum(
        max(0, b.promises[q] - b.bids[q])
        for b in past[-2:]
        if sum(b.bids.values())
        for q in s.order
        if q != p
    )
    # A desperate trailing player can try to deny a visible early win.
    if (
        not danger
        and max(points.values()) >= d.target
        and points[p] < max(points.values())
    ):
        if tactic == "spoiler" or style == "opportunist" and tactic != "grudge":
            return 0
    if danger or winning or (risk and tactic != "bluff"):
        return min(wallet, pledge + risk)
    if tactic == "bluff" and max(points.values()) > points[p]:
        return max(0, pledge - (3 if s.strikes == 0 else 1))
    short = wallet - pledge
    if (
        not s.strikes
        and style in ("controller", "opportunist")
        and short < 2
        and pledge * 4 > rent
    ):
        return max(0, pledge - 1)
    return pledge


def settle(
    r: Rules, s: State, d: Design, tactics: dict[str, str], past: list[Bill]
) -> tuple[State, Bill]:
    b = board(r, s, d)
    plan = promise(s, b.rent, past)
    profiles = r.scenario["planner"]["profiles"]
    bids = {
        p: bid(
            s,
            p,
            plan,
            b.rent,
            b.points,
            d,
            profiles[p]["name"],
            tactics.get(p, "normal"),
            past,
        )
        for p in s.order
    }
    return inspect_house(r, s, d, plan, bids)


def snapshot(r: Rules, s: State, d: Design) -> Data:
    b = board(r, s, d)
    return dict(
        points=b.points,
        full=sorted(b.full),
        leaders=b.leaders,
        rent=b.rent,
        doors=s.memory.get("doors", {}).copy(),
        installed=s.installed.copy(),
        active=s.active,
        cover=s.memory.get("cover", []).copy(),
        status=s.status,
        strikes=s.strikes,
        winner=s.winner,
        banked={p: v.banked.copy() for p, v in s.players.items()},
        hands={p: v.hand.copy() for p, v in s.players.items()},
        cash={p: v.cash for p, v in s.players.items()},
        tokens={p: free(s, d, p) for p in s.order},
        decor=sorted(active_decor(r, s)),
        left=len(s.decks["furnishings"]),
    )


def trade_window(
    r: Rules,
    s: State,
    d: Design,
    tactics: dict[str, str],
    events: list[Data],
    stats: Counter[str],
    show: bool,
) -> State:
    log: list[Data] = []
    out = market(r, s, d, tactics, log)
    for row in log:
        kind = row["event"]
        if kind == "TRADE_COMMITTED":
            stats["trades"] += 1
            stats["swaps"] += int(bool(row["swap"]))
            stats["bought" + row["buyer"]] += 1
            stats["sold" + row["seller"]] += 1
            if row["swap"]:
                stats["bought" + row["seller"]] += 1
                stats["sold" + row["buyer"]] += 1
            if show:
                row["state"] = snapshot(r, out, d)
        stats["offers"] += int(kind == "OFFER_CREATED")
        stats["counters"] += int(kind == "COUNTEROFFER_CREATED")
        events.append(row)
    return out


def tally(row: Data, stats: Counter[str], installed: set[str]) -> None:
    p = row["player"]
    stats[row["action"]] += 1
    stats["labor" + p] += int(row["action"] == "Work")
    stats["installs"] += row["cost"]
    stats["consent"] += int(bool(row["clearance"]))
    stats["cover"] += sum(x["cover"] > 0 for x in row["clearance"])
    stats["removals"] += len(row["returns"])
    stats["undo"] += sum(i in installed for i in row["returns"])
    if row["action"] == "Play":
        installed.add(row["card"])
    if v := row["visit"]:
        stats["visits"] += 1
        stats["guest"] += int(v["host"] != p)
        stats["payout"] += v["payout"]
        stats["free_draws"] += len(v["drawn"]) + len(v["host_drawn"])


def affordable_block(s: State, r: Rules, d: Design, bill: Bill) -> bool:
    return bool(
        bill.short
        and sum(v.cash for v in s.players.values()) >= bill.rent
        and max(board(r, s, d).points.values()) >= d.target
    )


def month(
    r: Rules,
    s: State,
    d: Design,
    tactics: dict[str, str],
    past: list[Bill],
    stats: Counter[str],
    trace: list[Data] | None,
) -> State:
    events: list[Data] = []
    installed: set[str] = set()
    while s.active:
        s = trade_window(r, s, d, tactics, events, stats, trace is not None)
        s, row = turn(r, s, d, tactics)
        tally(row, stats, installed)
        if trace is not None:
            row["state"] = snapshot(r, s, d)
            events.append(row)
    s = trade_window(r, s, d, tactics, events, stats, trace is not None)
    out, bill = settle(r, s, d, tactics, past)
    past.append(bill)
    stats["doubles"] += sum(
        n == 2 for n in Counter(s.memory.get("doors", {}).values()).values()
    )
    stats["on_edge"] += int(s.strikes == 2)
    stats["risky_win"] += int(affordable_block(s, r, d, bill))
    stats["paid"] += sum(bill.paid.values())
    stats["months"] += 1
    afford = sum(v.cash for v in s.players.values()) >= bill.rent
    stats["insolvent"] += int(not afford)
    stats["betrayal"] += int(afford and bool(bill.short))
    for p in s.order:
        stats["cost" + p] += bill.paid[p]
        stats["broke" + p] += int(afford and bill.bids[p] < bill.promises[p])
    b = board(r, out, d)
    stats["full"] += len(b.full)
    stats["mixed"] += sum(
        len({q for q, t in s.installed.values() if t == k}) > 1 for k in b.full
    )
    predicted = (
        32 + 8 * stats["Work"] + stats["payout"] - stats["installs"] - stats["paid"]
    )
    if predicted != sum(v.cash for v in out.players.values()):
        raise ValueError("Unbalanced household cash")
    if trace is not None:
        trace.append(
            dict(
                month=s.month,
                events=events,
                bill=asdict(bill),
                state=snapshot(r, out, d),
            )
        )
    return out


def simulate(
    base: Rules,
    seed: int,
    d: Design = DESIGN,
    tactics: dict[str, str] | None = None,
    trace: list[Data] | None = None,
) -> Data:
    tactics = dict(tactics or {})
    r = prepare_house(card_trial(base, "open"), d)
    if set(tactics.values()) - set(TACTICS) or set(tactics) - set(r.scenario["seats"]):
        raise ValueError("Unknown strategy or player")
    s, opening = deal(r, seed)
    if trace is not None:
        trace.append(
            dict(
                version=VERSION,
                design=asdict(d),
                seed=seed,
                opening=opening,
                order=s.order,
                tactics=tactics,
                profiles=r.scenario["planner"]["profiles"],
                trial=r.scenario["card_trial"],
                layout=s.layout,
                state=snapshot(r, s, d),
                bedrooms={p: v.room for p, v in s.players.items()},
            )
        )
    stats: Counter[str] = Counter()
    past: list[Bill] = []
    while s.status == "running":
        s = month(r, s, d, tactics, past, stats, trace)
    b = board(r, s, d)
    for p, v in s.players.items():
        stats["score" + p] = b.points[p]
        stats["cash"] += v.cash
        stats["goals"] += len(v.banked)
    stats["last"] = int(s.winner == s.order[(s.month + 2) % 4])
    stats["final_miss"] = int(s.month == 12 and bool(past[-1].short))
    stats["seen"] = 12 + stats["Draw"] + stats["free_draws"]
    return dict(
        opening=opening,
        winner=s.winner or "-",
        strikes=s.strikes,
        vp=max(b.points.values()),
        **stats,
    )
