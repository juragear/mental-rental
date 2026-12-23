"""Shared tokens v1. Isolated experiment, with engine actions tracking turns."""

from collections import Counter
from copy import deepcopy
from dataclasses import replace
from .access import Access, access_visit, observe
from .model import Data, Rules, State, setup
from .engine import (
    Action,
    owned,
    control,
    legal_actions,
    check,
    collect,
    goal_options,
    settle_month,
    score,
)
from .simulation import apply_choice, ask_first
from .room_bots import negotiate_key
from .planner import plan
from .bargaining import negotiate
from .household import rent_talk
from .lease import paid


def variant(base: Rules, n: int) -> Rules:
    if n < 1 or "table" not in base.scenario:
        raise ValueError("Positive pool and table rules required")
    r = deepcopy(base)
    r.config["ownership_tokens_per_player"] = n
    r.scenario["planner"]["depth"] = 1
    costs = r.scenario["household"]["event_tokens"]
    r.scenario["capacity_v1"] = {k: max(1, v) for k, v in costs.items()}
    for k in costs:
        costs[k] = 1
    return r


def cost(r: Rules, s: State, p: str, a: Action) -> int:
    if a.kind == "Play":
        return 1 - sum(s.installed[k][0] == p for k in a.returns)
    if a.kind == "Event":
        return int(r.scenario["capacity_v1"][r.cards[a.card].id])
    if a.kind in ("Work", "Draw"):
        return 0
    raise ValueError("Unsupported move")


def visit(
    r: Rules, s: State, p: str, used: set[str], reward: int, stats: Counter[str]
) -> None:
    offers = []
    for k, (owner, room) in sorted(s.installed.items()):
        if k in used or (owner != p and r.rooms[room].tag == "Bedroom"):
            continue
        host = control(r, s, room)
        fee = int(owner != p and host not in (None, p))
        offers.append((fee, owner != p, k, host))
    if not offers:
        return
    fee, guest, k, host = min(offers)
    used.add(k)
    s.players[p].cash += reward - fee
    if fee and host:
        s.players[host].cash += fee
    stats["visits"] += 1
    stats["guest"] += int(guest)


def move(
    r: Rules,
    s: State,
    p: str,
    spent: Counter[str],
    used: set[str],
    reward: int,
    stats: Counter[str],
    access: Access | None = None,
) -> State:
    n = r.config["ownership_tokens_per_player"]
    free = n - len(owned(s, p)) - spent[p]
    stats["turns"] += 1
    stats["empty"] += int(free == 0)
    all_moves = legal_actions(r, s, p)
    options = [a for a in all_moves if cost(r, s, p, a) <= free]
    stats["restricted"] += int(len(options) < len(all_moves))
    a, _, drop = plan(r, s, p, options)
    if access and access.seat == p and access.tactic == "amenity" and a.kind == "Play":
        preferred = [
            b
            for b in options
            if b.kind == "Play"
            and not b.approvals
            and r.cards[b.card].category == "Amenity"
            and r.rooms[b.room].tag != "Bedroom"
        ]
        if preferred:
            a, _, drop = plan(r, s, p, preferred)
            stats["priority"] += 1
    key, _ = negotiate_key(r, s, p, a)
    a, payment, _ = ask_first(r, s, p, a, options)
    t = apply_choice(r, s, p, {}, str(s.sequence), a, drop, key, payment)
    stats[a.kind] += 1
    if a.kind == "Event":
        spent[p] += cost(r, s, p, a)
    left = n - len(owned(t, p)) - spent[p]
    if left < 0:
        raise ValueError("Overdrawn")
    if a.kind in ("Play", "Event"):
        before = len(used)
        if left:
            if access and access.mode != "legacy":
                access_visit(r, t, p, used, reward, stats, access)
            else:
                visit(r, t, p, used, reward, stats)
            spent[p] += len(used) - before
        stats["blocked"] += int(not left and a.kind == "Play" and a.card not in used)
    return t


def close(r: Rules, s: State) -> State:
    agreement, discussion = rent_talk(r, s)
    preview, _ = collect(r, s, agreement)
    claims = {}
    if paid(s, preview):
        for p in s.order:
            if options := goal_options(r, preview, p):
                claims[p] = max(options, key=lambda k: r.cards[k].vp)
    broken = tuple(p for m in discussion for p in m.get("broken", []))
    return settle_month(r, s, claims, agreement, broken)[0]


def trial(
    base: Rules, seed: int, n: int, reward: int, access: Access | None = None
) -> Data:
    if reward < 2:
        raise ValueError("Need a positive guest benefit")
    r = variant(base, n)
    if access and access.tactic == "landlord":
        r.scenario["planner"]["profiles"][access.seat]["weights"]["position"] = 5.0
    s = setup(r, seed)
    opening = replace(s, game_id="").hash()
    stats: Counter[str] = Counter(
        {
            k: 0
            for k in "Play Work Draw Event visits guest empty restricted blocked".split()
        }
    )
    talks: list[Data] = []
    while s.status == "running":
        spent: Counter[str] = Counter()
        used: set[str] = set()
        while s.active:
            s = negotiate(r, s, talks, None)
            s = move(r, s, s.active or "", spent, used, reward, stats, access)
        if access:
            observe(r, s, access, stats)
        check(r, s)
        s = close(r, negotiate(r, s, talks, None))
        stats["months"] += 1
    assert stats["turns"] == 8 * stats["months"]
    return dict(
        seed=seed,
        n=n,
        reward=reward,
        opening=opening,
        winner=s.winner or "-",
        evicted=int(s.status == "evicted"),
        vp=max(score(r, s, p) for p in s.order),
        trades=sum(e["type"] == "TRADE_COMMITTED" for e in talks),
        **stats,
    )
