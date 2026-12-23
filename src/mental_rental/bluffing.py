"""Optional tactics over existing offers. No policy sees another seat's evaluation."""

from dataclasses import replace
from .model import Rules, State, Data
from .negotiation import Term, propose, respond
from .learned_seller import price_limit

Step = tuple[State, str, Data]


def configure(
    r: Rules,
    actors: str = "",
    response: str = "learn",
    speech: bool = True,
    rent: bool = True,
) -> Rules:
    if (
        len(set(actors)) != len(actors)
        or set(actors) - set("1234")
        or response not in ("learn", "trust", "call")
        or "bluffing" in r.scenario
        or not r.scenario.get("planner", {}).get("profiles")
    ):
        raise ValueError("Choose strategy seats and one response policy")
    spec = dict(
        version=1,
        actors=["P" + i for i in actors],
        response=response,
        speech=speech,
        rent=rent,
    )
    return replace(r, scenario=dict(r.scenario, bluffing=spec))


def terms(a: str, b: str, k: str, n: int) -> tuple[Term, ...]:
    return Term("hand", a, b, k), Term("cash", b, a, n)


def opening(
    r: Rules, s: State, p: str, offer: tuple[Term, ...], ev: Data
) -> tuple[Term, ...]:
    cfg = r.scenario.get("bluffing", {})
    if p not in cfg.get("actors", ()) or not ev.get("learned_seller") or ev.get("firm"):
        return offer
    b, k, n = offer[0].target, str(offer[0].value), int(offer[1].value)
    v = s.players[b]
    if n >= price_limit(r, (v.cash, v.rent)):
        return offer
    ev["ordinary_ask"] = n
    return terms(p, b, k, n + 1)


def signal(out: State, p: str, line: str, detail: Data) -> None:
    out.talk["claim"] = p
    detail["claim"] = line


def decision(s: State, p: str, q: str, mode: str) -> tuple[bool, int, int]:
    # A successful challenge means the speaker took the counter after claiming firm.
    folds, stands = s.memory.get("credibility", {}).get(p + q, [0, 0])
    return (mode == "call" or (mode == "learn" and folds > stands), folds, stands)


def pressure(r: Rules, s: State, o: Data, p: str, mode: str, step: Step) -> Step:
    out, kind, info = step
    q = o["proposer"]
    call, folds, stands = decision(s, p, q, mode)
    ev = info["evaluation"]
    item, money = o["terms"]
    n = money["value"]
    if (
        kind == "OFFER_ACCEPTED"
        and o["revision"] == 1
        and n > 1
        and s.talk["counters"]
        and s.talk["candidates"]
    ):
        info.update(challenge=call, folds=folds, stands=stands)
        if call:
            out = propose(r, s, p, terms(q, p, item["value"], n - 1), o["digest"])
            out.talk["counters"] -= 1
            out.talk["candidates"] -= 1
            info["reason"] = "I'll test the claim with a lower bid."
            kind = "COUNTEROFFER_CREATED"
        return out, kind, info
    if kind == "COUNTEROFFER_CREATED" and ev["delta"] >= ev["threshold"]:
        # Only concede if the original price already meets my own valuation floor.
        info.update(challenge=call, folds=folds, stands=stands)
        if not call:
            out = respond(s, p, o["digest"], "accept")
            info.pop("counter", None)
            info["reason"] = (
                "I can live with that price and don't want to lose the deal."
            )
            kind = "OFFER_ACCEPTED"
        else:
            info["reason"] = "I doubt that's your limit. I'll counter."
    elif kind == "COUNTEROFFER_CREATED":
        info["forced_counter"] = True
    return out, kind, info


def adjust(r: Rules, s: State, p: str, o: Data, step: Step) -> Step:
    cfg = r.scenario.get("bluffing")
    if not cfg:
        return step
    item, money = o["terms"]
    a, b, k, n = item["source"], item["target"], item["value"], money["value"]
    if not r.cards[k].rooms:
        return step
    out, kind, info = step
    control = r.scenario["planner"].get("buy_all", {}).get("seat") == p
    if (
        p == b
        and p in cfg["actors"]
        and not control
        and o["revision"] == 1
        and kind == "OFFER_ACCEPTED"
        and n > 1
        and s.talk["counters"]
        and s.talk["candidates"]
    ):
        out = propose(r, s, p, terms(a, b, k, n - 1), o["digest"])
        out.talk["counters"] -= 1
        out.talk["candidates"] -= 1
        kind = "COUNTEROFFER_CREATED"
        info.update(
            sandbag=True,
            reason="I'd pay full price. Hide my interest and offer a dollar less.",
        )
    if s.talk.get("claim") == o["proposer"] and not control:
        out, kind, info = pressure(
            r,
            s,
            o,
            p,
            cfg.get("overrides", {}).get(p, cfg["response"]),
            (out, kind, info),
        )
    previous = s.talk.get("test_claim")
    out.talk.pop("claim", None)
    out.talk.pop("test_claim", None)
    if previous and previous == p:
        pair = out.memory.setdefault("credibility", {}).setdefault(
            o["proposer"] + p, [0, 0]
        )
        folded = kind == "OFFER_ACCEPTED"
        pair[int(not folded)] += 1
        info["folded"] = folded
    if kind == "COUNTEROFFER_CREATED":
        if s.talk.get("claim") == o["proposer"]:
            out.talk["test_claim"] = o["proposer"]
        if info.get("sandbag") and cfg["speech"]:
            signal(out, p, "I barely need it. That's my best offer.", info)
    return out, kind, info


def plan_vote(
    r: Rules,
    s: State,
    p: str,
    amount: int,
    promise: int,
    danger: bool,
    reason: str,
    spare: int,
) -> tuple[int, str]:
    cfg = r.scenario.get("bluffing", {})
    if not cfg.get("rent") or p not in cfg["actors"] or not promise or danger:
        return amount, reason
    if s.month <= r.config["lease_months"] // 2:
        return max(
            amount, promise
        ), "Build trust now so my next promise carries weight."
    if spare >= promise and amount > 0 and amount <= promise:
        return 0, "I intended to keep this money when I made the pledge."
    return amount, reason


def individual(r: Rules, p: str, mode: str) -> Rules:
    if (
        p not in ("P1", "P2", "P3", "P4")
        or mode not in ("call", "learn", "trust")
        or "bluffing" not in r.scenario
    ):
        raise ValueError("Choose a bluff trial, seat and response")
    cfg = dict(r.scenario["bluffing"], overrides={p: mode})
    return replace(r, scenario=dict(r.scenario, bluffing=cfg))
