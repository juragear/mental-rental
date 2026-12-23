"""Staged trades. Only signed current revisions can move assets."""

from copy import deepcopy
from dataclasses import dataclass, asdict
from collections import Counter
from .engine import check
from .household import rent_arrival
from .model import Data, Rules, State, digest, integer

EVENTS = (
    "OFFER_CREATED",
    "COUNTEROFFER_CREATED",
    "OFFER_ACCEPTED",
    "OFFER_REJECTED",
    "OFFER_WITHDRAWN",
    "TALKS_CLOSED",
    "TRADE_COMMITTED",
    "TRADE_INVALIDATED",
)


@dataclass(frozen=True)
class Term:
    kind: str
    source: str
    target: str
    value: int | str


def transfer(r: Rules, s: State, out: State, t: Term) -> None:
    a, b, k = t.source, t.target, t.value
    if not isinstance(k, str) or k not in r.cards:
        raise ValueError("Unknown item")
    if t.kind == "hand":
        if k not in s.players[a].hand:
            raise ValueError("Stale holding")
        out.players[a].hand.remove(k)
        out.players[b].hand.append(k)
        rent_arrival(r, out, k)
        return
    if k not in s.installed or s.installed[k][0] != a:
        raise ValueError("Stale owner")
    if t.kind == "installed":
        if r.scenario.get("table", {}).get("secondhand"):
            # Packed furniture earns points and control only after a new installation.
            del out.installed[k]
            out.permissions.pop(k, None)
            out.players[b].hand.append(k)
        else:
            out.installed[k] = (b, s.installed[k][1])
    elif (
        t.kind == "access"
        and k in out.installed
        and b == s.active
        and not s.used
        and k not in s.permissions
        and r.cards[k].effect["op"] == "work_bonus"
    ):
        out.permissions[k] = b
    else:
        raise ValueError("Unsupported transfer or expired access")


def stage(r: Rules, s: State, terms: tuple[Term, ...]) -> tuple[State, set[str]]:
    out = deepcopy(s)
    affected: set[str] = set()
    paid: Counter[str] = Counter()
    seen: set[tuple[str, object]] = set()
    for t in terms:
        a, b, v = t.source, t.target, t.value
        assignment = t.kind in ("room", "rent")
        if a not in s.players or b not in s.players or assignment != (a == b):
            raise ValueError("Invalid parties")
        key = (t.kind, a if assignment else (a, b) if t.kind == "cash" else v)
        if key in seen:
            raise ValueError("Duplicate leg")
        seen.add(key)
        affected.update((a, b))
        if t.kind == "cash" and isinstance(v, int):
            paid[a] += integer(v, 1)
            if paid[a] > s.players[a].cash:
                raise ValueError("Unaffordable")
            out.players[a].cash -= v
            out.players[b].cash += v
        elif t.kind == "rent" and isinstance(v, int):
            out.players[a].rent = integer(v)
        elif t.kind == "room" and isinstance(v, str):
            out.players[a].room = v
            affected.update(
                q for q, x in s.players.items() if x.room in (s.players[a].room, v)
            )
        else:
            transfer(r, s, out, t)
    if (
        out == s
        or len(affected) < 2
        or (not r.scenario.get("open_trading") and s.active not in affected)
    ):
        raise ValueError("No exchange or missing active party")
    check(r, out)
    return out, affected


def current(s: State, signature: str) -> Data:
    offer: Data = s.talk.get("pending", {})
    if (
        not offer
        or signature != offer["digest"]
        or digest({k: v for k, v in offer.items() if k != "digest"}) != signature
    ):
        raise ValueError("Stale revision")
    if offer["window"] != [s.month, s.round, s.active, s.used] or s.status != "running":
        raise ValueError("Closed window")
    return offer


def next_party(s: State) -> str | None:
    o = s.talk["pending"]
    return next((q for q in o["participants"] if q not in s.talk["signed"]), None)


def propose(
    r: Rules, s: State, p: str, terms: tuple[Term, ...], prior: str | None = None
) -> State:
    old = current(s, prior) if prior else {}
    opened = r.scenario.get("open_trading")
    if (
        s.status != "running"
        or p not in s.players
        or (not old and (s.talk.get("pending") or (not opened and p != s.active)))
        or (old and next_party(s) != p)
    ):
        raise ValueError("Cannot propose")
    if opened and any(t.kind == "rent" for t in terms):
        raise ValueError("Use the household agreement to change monthly shares")
    disclosed = old.get("disclosed", {})
    hand = [t for t in terms if t.kind == "hand"]
    held = {t.value: t.source for t in hand}
    if len(held) != len(hand):
        raise ValueError("Duplicate hand transfer")
    if any(owner != p and disclosed.get(k) != owner for k, owner in held.items()):
        raise ValueError("Private holding")
    _, affected = stage(r, s, terms)
    if old and old["initiator"] not in affected:
        raise ValueError("Counter must include the original initiator")
    if p not in affected:
        raise ValueError("Missing proposer")
    if any(owner != p for owner in held.values()) and affected - set(
        old["participants"]
    ):
        raise ValueError("Cannot widen disclosure")
    i = s.order.index(p)
    parties = [q for q in s.order[i:] + s.order[:i] if q in affected]
    deal = old.get("negotiation_id", f"deal/{s.sequence}")
    rev = old.get("revision", 0) + 1
    offer = dict(
        state=s.hash(),
        negotiation_id=deal,
        offer_id=f"{deal}/{rev}",
        revision=rev,
        prior_offer_id=old.get("offer_id"),
        initiator=old.get("initiator", p),
        proposer=p,
        participants=parties,
        window=[s.month, s.round, s.active, s.used],
        disclosed=held,
        terms=[asdict(t) for t in terms],
    )
    offer["digest"] = digest(offer)
    out = deepcopy(s)
    out.sequence += 1
    out.talk.update(pending=offer, signed=[p])
    return out


def respond(s: State, p: str, signature: str, action: str) -> State:
    o = current(s, signature)
    allowed = {
        "withdraw": o["proposer"],
        "close": o["initiator"],
        "accept": next_party(s),
        "reject": next_party(s),
    }
    if not p or allowed.get(action) != p:
        raise ValueError("Wrong respondent")
    out = deepcopy(s)
    out.sequence += 1
    if action == "accept":
        out.talk["signed"].append(p)
    else:
        out.talk.pop("pending")
        out.talk.pop("signed")
    return out


def commit(r: Rules, s: State, signature: str) -> State:
    o = current(s, signature)
    if s.talk["signed"] != o["participants"]:
        raise ValueError("Missing consent")
    out, affected = stage(r, s, tuple(Term(**t) for t in o["terms"]))
    if affected != set(o["participants"]):
        raise ValueError("Changed parties")
    out.talk.pop("pending")
    out.talk.pop("signed")
    out.sequence += 1
    return out
