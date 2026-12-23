"""Run a finished-room table and audit external cash and private goals."""

from collections import Counter
from dataclasses import asdict
from .model import Rules, State, Data
from .finished_rooms import Design, board, deal, prepare, inspect_month
from .ownership_trial import SPACE_PROBES
from .room_policy import Month, turn
from .room_rent import Bill
from .bargaining import negotiate
from .room_market import PROBES, bargain

TACTICS = (
    "normal",
    "hold",
    "combo",
    "no_buy",
    "solo",
    "closed",
    "refuse",
    "late",
    "freeride",
    "shave",
    "opportunistic",
    "honest",
    "deny",
    "premium",
    "free",
    "landlord",
    "amenity",
    "raid",
)


def configure(r: Rules, tactics: dict[str, str]) -> None:
    seats = r.scenario["seats"]
    if set(tactics) - set(seats) or set(tactics.values()) - set(TACTICS):
        raise ValueError("Unknown seat or policy")
    planner = r.scenario["planner"]
    buyers = [p for p in seats if tactics.get(p) not in ("no_buy", "closed", "solo")]
    planner["furniture_partners"] = {
        p: buyers if tactics.get(p) not in ("hold", "closed", "solo", "combo") else []
        for p in seats
    }


def market(
    r: Rules, s: State, d: Design, stats: Counter[str], log: list[Data]
) -> State:
    rent = board(r, s, d).rent
    for v in s.players.values():
        v.rent = (rent + 3) // 4
    rows: list[Data] = []
    out = (
        bargain(r, s, d, rows)
        if r.scenario.get("price_rooms")
        else negotiate(r, s, rows, None)
    )
    for row in rows:
        item, payment = row["offer"]["terms"]
        k = item["value"]
        if not r.cards[k].rooms:
            raise ValueError("Objectives must stay private")
        kind = row["type"]
        if kind == "OFFER_CREATED":
            stats["offers"] += 1
        if kind == "TRADE_COMMITTED":
            stats["trades"] += 1
            stats["sales"] += payment["value"]
            stats["sold" + item["source"]] += 1
            stats["bought" + item["target"]] += 1
        log.append(
            dict(
                event=kind,
                seller=item["source"],
                buyer=item["target"],
                item=k,
                amount=payment["value"],
            )
        )
    return out


def tally(r: Rules, s: State, action: Data, stats: Counter[str]) -> None:
    kind = action["action"]
    stats[kind] += 1
    if kind not in ("Play", "Use"):
        return
    stats["installs"] += action.get("cost", 0)
    stats["consent"] += int(bool(action.get("fee")))
    stats["challenges"] += int(action.get("mode") == "challenge")
    stats["bedroom"] += int(kind == "Play" and bool(r.rooms[action["room"]].beds))
    visit = action["visit"]
    stats["requested"] += int("quote" in visit)
    if k := visit.get("item"):
        stats["free_draws"] += len(visit.get("drawn", [])) + len(
            visit.get("host_drawn", [])
        )
        stats["refunds"] += visit.get("refund", 0)
        stats["visits"] += 1
        stats["payout"] += visit["payout"]
        stats["fees"] += visit["fee"]
        stats["guest"] += int(s.installed[k][0] != action["player"])


def month_metrics(
    r: Rules, s: State, bill: Bill, data: Data, stats: Counter[str]
) -> None:
    stats["months"] += 1
    stats["squeeze"] += int(s.strikes == 2 and bill.short > 0)
    stats["bankrupt"] += int(sum(data["cash"].values()) < bill.rent and bill.short > 0)
    stats["skipped"] += int(not sum(bill.paid.values()))
    stats["mixed"] += sum(
        len({q for q, t in s.installed.values() if t == room}) > 1
        for room in data["full"]
    )
    stats["rent"] += bill.rent
    stats["paid"] += sum(bill.paid.values())
    stats["insolvent"] += int(sum(data["cash"].values()) < bill.rent)
    stats["controlled"] += len(data["leaders"])
    stats["full"] += len(data["full"])
    stats["majorities"] += int(
        max(Counter(data["leaders"].values()).values(), default=0) >= 3
    )
    stats["full_control"] += len(set(data["leaders"]) & set(data["full"]))
    for p in s.order:
        stats["broken"] += int(
            bill.bids[p] < bill.promises[p] and sum(data["cash"].values()) >= bill.rent
        )
        stats["cost" + p] += bill.paid[p]
        stats["control" + p] += sum(x == p for x in data["leaders"].values())
    funds = 32 + stats["Work"] * 8 + stats["payout"] - stats["installs"] - stats["paid"]
    if funds != sum(v.cash for v in s.players.values()) or s.spent_keys:
        raise ValueError("Cash mismatch or key use")


def reversals(events: list[Data], stats: Counter[str]) -> None:
    sold: dict[str, str] = {}
    installed: set[str] = set()
    for row in events:
        if row.get("event") == "TRADE_COMMITTED":
            k = row["item"]
            stats["resale"] += int(k in sold)
            stats["buyback"] += int(sold.get(k) == row["buyer"])
            sold[k] = row["seller"]
        if row.get("action") == "Play":
            stats["undo"] += sum(i in installed for i in row["returns"])
            stats["converted"] += int(row["card"] in sold)
            installed.add(row["card"])


def summary(r: Rules, s: State, d: Design, opening: str, stats: Counter[str]) -> Data:
    points = board(r, s, d).points
    if s.winner:
        w = s.winner
        stats["last"] = int(w == s.order[(s.month + 2) % 4])
        stats["room_size"] = r.rooms[s.players[w].room].slots
        stats["target"] = int(max(points.values()) >= d.target and s.month < 12)
    for p, v in s.players.items():
        stats["score" + p] = points[p]
        stats["goals"] += len(v.banked)
        stats["cash"] += v.cash
    return dict(
        opening=opening,
        winner=s.winner or "-",
        strikes=s.strikes,
        vp=max(points.values()),
        tie=int(list(points.values()).count(max(points.values())) > 1),
        **stats,
    )


def start(base: Rules, d: Design, tactics: dict[str, str], pricing: str) -> Rules:
    r = prepare(base, d)
    configure(r, tactics)
    r.scenario.pop("market_probe", None)
    if pricing in PROBES:
        if r.scenario.get("card_trial", {}).get("variant") != "refit":
            raise ValueError("Market probes require furnishings v2")
        if pricing in SPACE_PROBES and set(tactics.values()) - {"normal", "hold"}:
            raise ValueError("Space comparison requires ordinary or withholding bots")
        r.scenario["market_probe"] = pricing
    elif pricing not in ("rooms", "frozen", "consent", "recall", "scarce"):
        raise ValueError("Unknown market")
    r.scenario.update(
        price_rooms=pricing not in ("frozen", "consent"),
        recall=pricing in ("recall", "scarce"),
        scarce=pricing == "scarce",
        ask_space=pricing != "frozen",
    )
    return r


def simulate(
    base: Rules,
    seed: int,
    d: Design,
    tactics: dict[str, str],
    trace: list[Data] | None = None,
    pricing: str = "rooms",
    catch_up: bool = False,
) -> Data:
    r = start(base, d, tactics, pricing)
    r.scenario["catch_up"] = catch_up
    s, opening = deal(r, seed)
    history: list[Bill] = []
    stats: Counter[str] = Counter()
    if trace is not None:
        trace.append(
            dict(
                design=asdict(d),
                opening=opening,
                seed=seed,
                tactics=tactics,
                pricing=pricing,
                catch_up=catch_up,
                order=s.order,
                players={p: asdict(v) for p, v in s.players.items()},
            )
        )
        if "card_trial" in r.scenario:
            trace[-1]["trial"] = r.scenario["card_trial"].copy()
    while s.status == "running":
        m = Month()
        events: list[Data] = []
        while s.active:
            s = market(r, s, d, stats, events)
            p = s.active
            assert p is not None
            stats["empty"] += int(
                sum(q == p for q, _ in s.installed.values()) + m.spent[p] == d.tokens
            )
            s, action = turn(r, s, d, m, tactics)
            tally(r, s, action, stats)
            stats["labor" + p] += int(action["action"] == "Work")
            events.append(action)
        s = market(r, s, d, stats, events)
        s, bill, data = inspect_month(r, s, d, history, tactics)
        history.append(bill)
        reversals(events, stats)
        month_metrics(r, s, bill, data, stats)
        if trace is not None:
            trace.append(
                dict(
                    month=len(history),
                    events=events,
                    bill=asdict(bill),
                    installed=s.installed,
                    **data,
                )
            )
    return summary(r, s, d, opening, stats)
