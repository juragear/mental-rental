"""Opt-in bot comparison for Communal. No occupancy, action or scoring changes."""

from collections import Counter
from dataclasses import asdict

from .bedroom_access import History, NAMES, Profile, best, outside, terms
from .bedroom_cards import EDITIONS, get_card
from .bedroom_play import Choice, choices
from .bedrooms import Home, stage, start
from .communal_run import (
    METRICS,
    access_lines,
    apply_turn,
    count_bargains,
    inspect_month,
    profile,
    record,
    trade,
)
from .model import Data, digest
from .room_block import follow_block, propose_block
from .room_exchange import negotiate
from .room_install import follow_install, propose_install

VERSION = "access-bots-2"


def lines(d: Data) -> list[str]:
    if not d:
        return []
    p, q = d["seller"], d["buyer"]
    room = NAMES[d["room"]]
    if d["kind"] == "block":
        return [f"{p} to {q} · {d['reason']}", f"{q} · I'll try to join you."]
    if d["kind"] == "install":
        name = get_card(d["item"]).name
        return [
            f"{p} to {q} · I'll put the {name} in the {room}. Leave it open next circuit?",
            f"{q} · Deal.",
        ]
    messages = [f"{p} · I'm eyeing the last spot in the {room}. Anyone need it?"]
    for b in d["bids"]:
        if b["player"] != q and b["offer"]:
            messages.append(f"{b['player']} · I'll cover ${b['offer']} of your rent.")
        if b["item"]:
            messages.append(
                f"{b['player']} · I can trade you my {get_card(b['item']).name} for it."
            )
    if d.get("package_declined"):
        messages.append("No furniture changed hands.")
    if d["kind"] == "rent":
        return messages + access_lines(d)
    if t := d.get("trade"):
        item = get_card(t["item"]).name
        payment = get_card(t["swap"]).name if t["swap"] else f"${t['amount']}"
        messages.append(
            f"{p} · Deal. I'll give you {payment} for the {item} and go elsewhere."
        )
    return messages


def commitments(
    s: Home, style: Profile, h: History, options: list[Choice], events: list[Data]
) -> Choice | None:
    for d in reversed(events):
        if d.get("partner") != s.active:
            continue
        if d["kind"] == "block":
            move = follow_block(s, style, h, options, d)
        else:
            move = follow_install(s, style, h, options, d)
        if move:
            return move
    return None


def decide(
    s: Home,
    style: Profile,
    h: History,
    events: list[Data],
    options: list[Choice] | None = None,
) -> tuple[Home, Choice, Data]:
    private = style.confined and style.solo == s.active
    options = options or choices(
        s,
        False if private else style.shared,
        confined=private,
        commitment=terms(h.deals, s.active),
    )
    if choice := commitments(s, style, h, options, events):
        return s, choice, {}
    block = propose_block(s, style, h, options)
    plan = block or propose_install(s, style, h, options)
    if plan:
        move, pact = plan
        d = dict(
            pact,
            kind="block" if block else "install",
            seller=s.active,
            buyer=pact["partner"],
            month=s.month,
            turn=s.turn,
            accepted=True,
            attempted=False,
            used=False,
            original_vp=best(options).vp,
        )
        return s, move, d
    paid = {
        d["buyer"]
        for d in events
        if d["accepted"]
        and d["kind"] in ("rent", "furniture")
        and d["month"] == s.month
        and d["turn"] // 4 == s.turn // 4
    }
    offer = negotiate(s, options, style, h, paid)
    if not offer.get("accepted"):
        return s, best(options), offer
    if t := offer.get("trade"):
        s, _ = stage(s, dict(type="deal", **t))
        options = choices(s, style.shared, commitment=terms(h.deals, s.active))
    return s, outside(options, offer["room"]), offer


def observe(s: Home, c: Choice, events: list[Data]) -> None:
    room = c.move["room"]
    for d in events:
        if not d["accepted"]:
            continue
        same = d["month"] == s.month and d["turn"] // 4 == s.turn // 4
        if d["kind"] == "install":
            if same and d["partner"] == s.active:
                d["benefit_now"] = (
                    c.visit is not None
                    and c.move["visits"][c.visit]["item"] == d["item"]
                )
            if s.month != d["due_month"] or s.turn >= 4:
                continue
            if d["partner"] == s.active:
                d["attempted"] = True
                d["still_there"] = d["item"] in s.rooms[d["room"]]
                d["yielded"] = room != d["room"]
            if d["installer"] == s.active:
                d["used"] = room == d["room"]
                d["benefit_later"] = (
                    c.visit is not None
                    and c.move["visits"][c.visit]["item"] == d["item"]
                )
            continue
        if not same:
            continue
        if d["buyer"] == s.active:
            d["attempted"] = True
            d["used"] = room == d["room"]
            d["buyer_vp"] = c.vp
        if d.get("target") == s.active:
            d["full"] = len(s.doors.get(d["room"], [])) == s.capacity
            d["target_vp"] = c.vp


def acting(
    s: Home,
    style: Profile,
    h: History,
    events: list[Data],
    z: Counter[str],
    log: list[Data] | None,
    decline: tuple[int, int] | None,
) -> Home:
    s = trade(s, h, style, z, log)
    if (s.month, s.turn) == decline:
        # Control for a single voluntary deal. Keep the prior furniture market.
        c = best(choices(s, style.shared, commitment=terms(h.deals, s.active)))
        d: Data = {}
    else:
        s, c, d = decide(s, style, h, events)
    return commit(s, c, d, style, events, z, log, [])


def commit(
    s: Home,
    c: Choice,
    d: Data,
    style: Profile,
    events: list[Data],
    z: Counter[str],
    log: list[Data] | None,
    dialogue: list[str],
) -> Home:
    observe(s, c, events)
    if d:
        if not style.access or (style.solo or style.skip_access) in (
            d["seller"],
            d["buyer"],
        ):
            raise ValueError("Disabled participant in access negotiation")
        if (
            d["kind"] in ("rent", "furniture")
            and (c.move["room"] != d["room"]) != d["accepted"]
        ):
            raise ValueError("Access decision and action disagree")
        d["played_room"] = c.move["room"]
        d["played_card"] = c.move["card"]
        d["played_vp"] = c.vp
        events.append(d)
        if t := d.get("trade"):
            if not style.market or (style.skip_market or style.solo) in (
                t["seller"],
                t["buyer"],
            ):
                raise ValueError("Disabled participant traded furniture")
            z["sales"] += 1
            z["swaps"] += int(bool(t["swap"]))
            if log is not None:
                record(
                    log, s, s.month, 1 + s.turn // 4, [], event="TRADE_COMMITTED", **t
                )
    return apply_turn(
        s, c, style, z, log, d, dialogue + lines(d) if log is not None else []
    )


def totals(events: list[Data]) -> Data:
    counts = count_bargains([d for d in events if d["kind"] == "rent"])
    for d in events:
        if d["kind"] == "rent":
            continue
        counts["offers"] += 1
        if not d["accepted"]:
            continue
        if not d["attempted"] and d["kind"] != "install":
            raise ValueError("Missed response to room agreement")
        counts["deals"] += 1
        counts["used"] += int(d["used"])
        delivered = d["used"]
        if d["kind"] == "install":
            delivered = d.get("benefit_now") and d.get("yielded") and d["used"]
        counts["delivered"] += int(bool(delivered))
    return counts


def play(
    seed: int,
    shared: bool,
    trial: str = "full",
    seat: str = "",
    log: list[Data] | None = None,
    *,
    decline: tuple[int, int] | None = None,
    edition: str = "communal",
) -> tuple[Data, list[Data]]:
    if decline is not None and trial != "full":
        raise ValueError("A single refusal requires the full negotiation policy")
    style = profile(shared, trial, seat)
    if edition not in ("communal", "kitchen"):
        raise ValueError("Unsupported access panel edition")
    s = start(seed, edition=edition)
    h = History()
    z: Counter[str] = Counter()
    events: list[Data] = []
    opening = digest([s.hands, s.deck, s.reserve])
    record(log, s, 1, 1, [])
    while s.status == "running":
        while s.active:
            s = acting(s, style, h, events, z, log, decline)
        s = inspect_month(s, h, style, z, log)
    result = dict(
        seed=seed,
        edition=s.edition,
        shared=int(shared),
        trial=trial,
        seat=seat,
        opening=opening,
        winner=s.winner or "-",
        evicted=int(not s.winner),
        strikes=s.strikes,
        **s.points,
        **{k: z[k] for k in METRICS},
        **totals(events),
    )
    return result, events


def replay(
    seed: int,
    shared: bool = True,
    trial: str = "full",
    seat: str = "",
    *,
    edition: str = "communal",
) -> Data:
    rows: list[Data] = []
    result, events = play(seed, shared, trial, seat, rows, edition=edition)
    return dict(
        seed=seed,
        version=VERSION,
        cards=EDITIONS[edition],
        profile=asdict(profile(shared, trial, seat)),
        result=result,
        offers=events,
        rows=rows,
    )
