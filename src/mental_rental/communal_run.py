"""Matched-seed Bedrooms experiments. Each game has its own board and public memory."""

from collections import Counter
from dataclasses import asdict
from .bedroom_access import NAMES, History, Profile, decision, rent, terms
from .bedroom_cards import EDITIONS, get_card
from .bedroom_trade import market
from .bedroom_play import Choice
from .bedrooms import SEATS, COMMON, Home, stage, start, snapshot
from .model import Data, digest

VERSION = "communal-panel-2"
SEATED = ("solo", "bedroom", "skip_access", "skip_market", "honest_seat")
TRIALS = ("full", "honest", "silent", "noaccess") + SEATED


def profile(shared: bool, trial: str, seat: str) -> Profile:
    if trial not in TRIALS or bool(seat) != (trial in SEATED):
        raise ValueError("Unknown panel arm or missing solo seat")
    return Profile(
        shared,
        seat if trial in ("solo", "bedroom") else "",
        trial == "bedroom",
        trial not in ("silent", "honest"),
        trial != "silent",
        trial not in ("noaccess", "silent"),
        skip_access=seat if trial == "skip_access" else "",
        skip_market=seat if trial == "skip_market" else "",
        honest=seat if trial == "honest_seat" else "",
    )


def access_lines(a: Data) -> list[str]:
    if not a:
        return []
    q, p = a["buyer"], a["seller"]
    name = NAMES[a["room"]]
    lines = [
        f"{q} to {p} · Leave me the {name} and I’ll cover ${a['offer']} of your rent."
    ]
    if a["bluff"]:
        lines.append(
            f"{q} · That’s my limit. (Bluff · willing to cover ${a['limit']}.)"
        )
    if a["counter"]:
        lines.append(f"{p} · Make it ${a['counter']} and you’ve got a deal.")
    if a["price"]:
        lines.append(f"Agreed · {q} promises ${a['price']} toward {p}’s rent.")
    else:
        lines.append(f"{q} · Too much. Keep the spot.")
    return lines


def trade_lines(a: Data) -> list[str]:
    p, q = a["seller"], a["buyer"]
    lines = [f"{p} to {q} · {get_card(a['item']).name} for ${a['ask']}?"]
    if a["counter"] is not None:
        amount = a["amount"]
        offer = get_card(a["swap"]).name if a["swap"] else ""
        delta = (
            f" + ${amount}"
            if amount > 0
            else f" if you add ${-amount}"
            if amount
            else ""
        )
        lines.append(f"{q} · How about {offer + delta if offer else f'${amount}'}?")
    lines.append(("Signed" if a["accepted"] else "Declined") + " · " + a["reason"])
    return lines


def rent_lines(deals: list[Data], r: Data) -> list[str]:
    lines = []
    for d in deals:
        q, p = d["buyer"], d["seller"]
        lines.append(
            f"{q} for {p} · ${d['price']} promised, ${d['planned']} in the plan, ${d['reneged']} withheld."
        )
    for p in SEATS:
        if r["bids"][p] < r["promises"][p]:
            lines.append(f"{p} · Agreed to ${r['promises'][p]}, bid ${r['bids'][p]}.")
    return lines


def record(
    log: list[Data] | None,
    s: Home,
    month: int,
    round_no: int,
    lines: list[str],
    **facts: object,
) -> None:
    if log is not None:
        log.append(
            dict(
                month=month,
                round=round_no,
                state=snapshot(s),
                talk=lines,
                **facts,
            )
        )


def trade(
    s: Home, h: History, style: Profile, z: Counter[str], log: list[Data] | None
) -> Home:
    blocked = style.solo or style.skip_market
    costs = {p: terms(h.deals, p) for p in SEATS} if h.deals else None
    a = market(s, blocked, style.shared, h.distrust, costs) if style.market else None
    if not a:
        return s
    z["pitch"] += 1
    z["card_counter"] += int(a["counter"] is not None)
    if blocked in (a["seller"], a["buyer"]):
        raise ValueError("Solo bot traded")
    if a["accepted"]:
        msg = {k: a[k] for k in ("seller", "buyer", "amount", "item", "swap")}
        s, _ = stage(s, dict(type="deal", **msg))
        z["sales"] += 1
        z["swaps"] += int(bool(a["swap"]))
    if log is not None:
        event = "TRADE_COMMITTED" if a["accepted"] else "OFFER_REJECTED"
        record(
            log,
            s,
            s.month,
            1 + s.turn // 4,
            trade_lines(a),
            event=event,
            **{k: v for k, v in a.items() if k != "reason"},
        )
    return s


def acting(
    s: Home,
    h: History,
    style: Profile,
    z: Counter[str],
    log: list[Data] | None,
    offers: list[Data],
) -> Home:
    s = trade(s, h, style, z, log)
    c, a = decision(s, style, h)
    if a:
        if (style.solo or style.skip_access) in (a["seller"], a["buyer"]):
            raise ValueError("Solo bot made an access deal")
        if (c.move["room"] != a["room"]) != a["accepted"]:
            raise ValueError("Promised move did not match action")
        offers.append(a)
    return apply_turn(
        s, c, style, z, log, a, access_lines(a) if log is not None else []
    )


def apply_turn(
    s: Home,
    c: Choice,
    style: Profile,
    z: Counter[str],
    log: list[Data] | None,
    a: Data,
    talk: list[str],
) -> Home:
    p = s.active
    before = s.turn
    s, row = stage(s, dict(type="turn", index=c.move["index"], visit=c.visit))
    room = row["room"]
    if style.confined and style.solo == p and room in COMMON:
        raise ValueError("Bedroom bot left home")
    z["turns"] += 1
    z["work"] += int(row["action"] == "Work")
    z["public"] += int(room in COMMON)
    z["cost"] += row["cost"]
    z["removals"] += len(row["returns"])
    z["installs"] += int(row["action"] == "Play")
    if v := row["visit"]:
        if partner := v.get("partner"):
            z["income"] += partner["cash"]
            z["public_vp"] += partner["vp"]
        z["income"] += v["cash"]
        z["combos"] += 1
        z["public_combos"] += int(room in COMMON)
        z["public_vp" if room in COMMON else "private_vp"] += v["vp"]
        z["goals"] += int(not get_card(v["effect"]).slots)
    if log is not None:
        record(log, s, s.month, 1 + before // 4, talk, access=a, **row)
    return s


def inspect_month(
    s: Home, h: History, style: Profile, z: Counter[str], log: list[Data] | None
) -> Home:
    meeting = rent(s, style, h)
    m = s.month
    short = sum(meeting["bids"].values()) < s.rent
    enough = sum(s.cash.values()) >= s.rent
    z["affordable_misses"] += int(short and enough)
    z["underbids"] += sum(meeting["bids"][p] < meeting["promises"][p] for p in SEATS)
    z["months"] += 1
    z["rent"] += s.rent
    s, bill = stage(
        s, dict(type="rent", promises=meeting["promises"], bids=meeting["bids"])
    )
    z["paid"] += sum(bill["paid"].values())
    if sum(s.cash.values()) != 32 + 8 * z["work"] + z["income"] - z["paid"] - z["cost"]:
        raise ValueError("Cash mismatch")
    if sum(s.points.values()) != z["public_vp"] + z["private_vp"]:
        raise ValueError("Score mismatch")
    if log is not None:
        record(
            log,
            s,
            m,
            3,
            rent_lines(h.deals, meeting),
            bill=bill,
            initial=meeting["initial"],
        )
    h.deals.clear()
    return s


def count_bargains(offers: list[Data]) -> Data:
    deals = [a for a in offers if a["accepted"]]
    if not all(a["attempted"] for a in deals):
        raise ValueError("Missing later action")
    return dict(
        offers=len(offers),
        deals=len(deals),
        counter=sum(bool(a["counter"]) for a in offers),
        used=sum(a["used"] for a in deals),
        bluffs=sum(a["bluff"] for a in offers),
        called=sum(a["called"] for a in offers),
        raised=sum(a["called"] and a["accepted"] for a in offers),
        short_plan=sum(a["planned"] < a["price"] for a in deals),
        broken=sum(a["reneged"] > 0 for a in deals),
        delivered=sum(
            a["reneged"] == 0 and a["price"] == a["planned"] and a["used"]
            for a in deals
        ),
        pledged=sum(a["price"] for a in deals),
        included=sum(a["planned"] for a in deals),
        withheld=sum(a["reneged"] for a in deals),
    )


METRICS = """turns months rent paid work public cost income removals installs combos
public_combos public_vp private_vp goals pitch card_counter sales swaps affordable_misses underbids""".split()


def simulate(
    seed: int,
    edition: str,
    shared: bool,
    trial: str = "full",
    seat: str = "",
    log: list[Data] | None = None,
) -> tuple[Data, list[Data]]:
    style = profile(shared, trial, seat)
    s = start(seed, edition=edition)
    h = History()
    z: Counter[str] = Counter()
    offers: list[Data] = []
    opening = digest([s.hands, s.deck, s.reserve])
    record(log, s, 1, 1, [])
    while s.status == "running":
        while s.active:
            s = acting(s, h, style, z, log, offers)
        s = inspect_month(s, h, style, z, log)
    result = dict(
        seed=seed,
        edition=edition,
        shared=int(shared),
        trial=trial,
        seat=seat,
        opening=opening,
        winner=s.winner or "-",
        evicted=int(not s.winner),
        strikes=s.strikes,
        **s.points,
        **{k: z[k] for k in METRICS},
        **count_bargains(offers),
    )
    return result, offers


def replay(
    seed: int,
    edition: str = "communal",
    shared: bool = True,
    trial: str = "full",
    seat: str = "",
) -> Data:
    rows: list[Data] = []
    result, offers = simulate(seed, edition, shared, trial, seat, rows)
    return dict(
        seed=seed,
        version=VERSION,
        cards=EDITIONS[edition],
        profile=asdict(profile(shared, trial, seat)),
        result=result,
        offers=offers,
        rows=rows,
    )
