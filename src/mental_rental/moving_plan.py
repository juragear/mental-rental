"""Two-turn room projections and bargaining based on observable history."""

from dataclasses import dataclass, replace
from .moving import Game, View, ROOMS, STYLES, order, sell, view, matching
from .moving_policy import (
    Choice,
    GROW,
    cost_item,
    current_share,
    dollar,
    legal,
    slot_value,
)


@dataclass(frozen=True)
class History:
    requests: tuple[tuple[int, str], ...]
    friends: tuple[int, ...]
    grudges: tuple[int, ...]
    last: bool
    second: bool


def memory(g: Game, p: int) -> History:
    asks: list[tuple[int, str]] = []
    friends = [0] * 4
    grudges = [0] * 4
    turns = 0
    for e in g.logs:
        actor, kind = e["seat"], e["event"]
        if kind == "ask" and e["week"] >= g.week - 1 and actor != p:
            asks.append((actor, e["item"]))
        if kind == "sale" and e["cost"] and p in (actor, e["seller"]):
            friends[e["seller"] if actor == p else actor] += 1
        if kind in ("item_theft", "cash_theft", "steal") and e["victim"] == p:
            if e.get("amount", e.get("item")):
                grudges[actor] += 1
        if kind == "turn" and actor == p and g.week == e["week"]:
            turns += 1
    return History(
        tuple(asks),
        tuple(friends),
        tuple(grudges),
        g.week == g.last_week and turns == 2,
        turns == 2,
    )


def target(v: View, h: History) -> int:
    return max(
        order(v.p + 1)[:3],
        key=lambda q: v.points[q]
        + min(3, h.grudges[q])
        + 0.5 * sum(i == q for i, _ in h.requests),
    )


def project(v: View, r: int) -> View:
    """Project the guaranteed part of one placement, excluding unknown draws."""
    hand = list(v.hand)
    if v.needs[r] in hand:
        hand.remove(v.needs[r])
    needs, slots = list(v.needs), list(v.slots)
    slots[r] += 2 if v.two_items else 1
    needs[r] = v.recipes[r][1 if v.two_items else slots[r]]
    return replace(v, hand=tuple(hand), slots=tuple(slots), needs=tuple(needs))


def route(v: View, r: int, h: History) -> tuple[float, str]:
    """Discount future slots for the chance a rival takes them first."""
    score = slot_value(v, r)
    risk = STYLES[v.p].risk
    if r == 1 and v.slots[r] < (1 if v.setup_pay else 2):
        q = target(v, h)
        score += risk * (0.55 + 0.14 * v.points[q] + 0.4 * min(3, h.grudges[q]))
    if v.slots[r] == 2:
        return score + 0.35 * max(0, 5 - v.week) / 5, ""
    if h.last:
        return score, ""
    nxt = project(v, r)
    item = nxt.needs[r]
    rivals = sum(s == item for _, s in h.requests)
    price = slot_value(nxt, r)
    if item not in nxt.hand:
        return score - (0.2 + 0.15 * min(2, rivals)) * price, ""
    chance = 0.73 / (1 + 0.45 * rivals)
    return score + chance * price, item


def gain(v: View, a: Choice) -> float:
    if a.kind == "host":
        return 1
    if a.kind == "play":
        if v.slots[a.room] == 2:
            if v.room_title_holders and v.room_title_holders[a.room] == v.p:
                return 0
            return int(v.finish_ip)
        return int(
            not v.finish_ip
            and v.slots[a.room] == 1
            and (a.room == 2 or (a.room == 0 and max(v.points) > 0))
        )
    if v.goal in (4, 5):
        return 0
    if a.card.endswith("G"):
        return GROW[int(a.card[:-1]) - 1]
    return 0


def savings(v: View) -> int:
    """Target enough to cover the current fair share and a growing bond."""
    return current_share(v) + min(
        v.escape_cash, max(2 * v.week, (v.escape_cash * v.points[v.p]) // v.goal)
    )


def budget_score(v: View, h: History, a: Choice) -> float:
    """Estimate remaining work shifts and the IP needed per other turn."""
    future = v.last_week - v.week
    turns = 2 * future + 2 - int(h.second)
    rent_target = v.base_share * future + current_share(v)
    short = max(0, rent_target + v.escape_cash - v.funds)
    shifts = (short + 7) // 8
    need = max(0, v.goal - v.points[v.p])
    if v.final_ranking and h.last:
        gap = max(v.points) - v.points[v.p]
        need = max(1, gap + int(not v.recent_tiebreak))
    urgency = min(2.5, need / max(1, turns - shifts))
    if a.kind == "work" or a.card.endswith("E"):
        if not short:
            return -1.5
        if v.funds < savings(v):
            return 0.55 if not h.last or need == 0 else 0
        return -0.55
    delta = min(need, gain(v, a))
    score = 0.6 * urgency * delta
    if a.owner not in (v.p, -1):
        score -= 0.2 * a.cost
    if h.second and v.funds < v.base_share and v.strikes == v.strike_limit - 1:
        score -= 2
    if h.last and delta >= need and v.funds - a.cost >= v.escape_cash and need:
        score += 4
    return score


def revise(v: View, a: Choice, h: History) -> Choice:
    score = route(v, a.room, h)[0] if a.kind == "play" else a.score
    if (
        v.follow_up
        and a.kind == "activate"
        and (a.card.endswith("E") or a.card in ("5L", "14L"))
    ):
        score += 0.7 * max(
            (
                slot_value(v, r)
                for r, item in enumerate(v.needs)
                if item in v.hand and (not v.opening_only or not v.slots[r])
            ),
            default=0,
        )
    reserve = current_share(v)
    own = v.points[v.p]
    if a.kind == "work":
        if v.funds >= reserve and own < v.goal - (1 if v.goal in (4, 5) else 3):
            score *= 0.65
        if (
            own >= v.goal - (1 if v.goal in (4, 5) else 2)
            and v.funds < reserve + v.escape_cash
        ):
            score += 1.6
    if a.card and a.owner != v.p:
        score -= max(0, v.points[a.owner] - own) * 0.06
        if (
            v.points[a.owner] >= v.goal - (1 if v.goal in (4, 5) else 2)
            and own + gain(v, a) < v.goal
        ):
            score -= 2.5
    if own < v.goal <= own + gain(v, a):
        score += 3
    if (
        h.last
        and own >= v.goal
        and v.funds < reserve + v.escape_cash
        and a.kind == "work"
    ):
        score += 4
    return replace(a, score=score + (budget_score(v, h, a) if v.budget else 0))


def willingness(v: View, h: History, buyer: int, item: str, r: int) -> tuple[int, str]:
    if item not in v.hand:
        return -1, "absent"
    single = v.hand.count(item) == 1
    conflict = single and (
        v.slots[r] == 2 or any(cost_item(v, k) == item for k in v.owns)
    )
    if (
        v.points[buyer] >= v.goal - (1 if v.goal in (4, 5) else 2)
        and v.points[buyer] > v.points[v.p]
        and v.slots[r] == 2
    ):
        return -1, "block"
    if (
        single
        and not h.last
        and v.slots[r] < 2
        and v.recipes[r][v.slots[r] + 1] in v.hand
    ):
        return -1, "reserve"
    a = STYLES[v.p]
    distrust = min(3, int(a.trust * v.short[buyer]) + h.grudges[buyer])
    loyal = int(h.friends[buyer] >= 2 and not distrust)
    return max(
        1, 1 + a.markup + int(conflict) * 2 + distrust - loyal - int(not single)
    ), "price"


def bargain(g: Game, p: int, r: int, limit: int, item: str) -> bool:
    bids = []
    g.record(p, "ask", item=item, room=ROOMS[r], limit=limit)
    for q in order(p + 1)[:3]:
        w = view(g, q)
        price, why = willingness(w, memory(g, q), p, item, r)
        bluff = (
            price > 0 and w.hand.count(item) == 1 and g.rng.random() < STYLES[q].bluff
        )
        if bluff:
            price, why = -1, "bluff"
        g.record(q, "quote", buyer=p, price=price, item=item, bluff=bluff, reason=why)
        if price > 0:
            bids.append((price, q))
    for price, q in sorted(bids):
        if price > limit:
            w = view(g, q)
            floor = price - int(w.funds < w.base_share or w.hand.count(item) > 1)
            ok = limit >= floor
            g.record(p, "counter", seller=q, offer=limit, accepted=ok)
            if not ok:
                continue
            price = limit
        sell(g, p, q, item, price)
        return True
    return False


def purchase(g: Game, v: View, h: History, a: Choice) -> Choice:
    if not v.funds:
        return a
    options = []
    for r, s in enumerate(v.needs):
        if not s or s in v.hand:
            continue
        score, _ = route(v, r, h)
        if v.budget:
            score = revise(v, Choice(score, "play", r), h).score
        worth = score - a.score + 0.55
        limit = min(v.funds, int(worth / dollar(v)))
        if v.budget and v.funds <= savings(v):
            limit = min(limit, max(0, v.funds - current_share(v)))
        if limit >= 1:
            options.append((score, r, limit))
    for score, r, limit in sorted(options, reverse=True)[:2]:
        if any(bargain(g, v.p, r, limit, item) for item in matching(g, r)):
            return Choice(score, "play", r)
    return a


def rental(g: Game, v: View, a: Choice) -> bool:
    p, q = v.p, a.owner
    w = view(g, q)
    owner_history = memory(g, q)
    danger = v.points[p] + gain(v, a) >= v.goal
    veto = danger and w.points[q] < v.goal
    avoid = w.points[q] >= v.goal - 1 and v.points[p] + gain(v, a) < v.goal
    ask = a.cost + int(
        owner_history.grudges[p] > 0
        or v.points[p] >= v.goal - (1 if v.goal in (4, 5) else 3)
    )
    offer = min(v.funds, STYLES[p].borrow, ask)
    agreed = not veto and not avoid and (offer >= ask or w.funds < w.base_share)
    agreed = agreed and legal(replace(v, funds=v.funds - offer), a.card)
    g.record(
        p,
        "rental",
        owner=q,
        card=a.card,
        ask=ask,
        offer=offer,
        accepted=agreed,
        reason="block" if veto else "avoid" if avoid else "price",
    )
    return agreed


def choose(g: Game, v: View, actions: list[Choice]) -> Choice:
    h = memory(g, v.p)
    ordered = sorted(
        (revise(v, a, h) for a in actions), key=lambda a: a.score, reverse=True
    )
    deal = purchase(g, v, h, ordered[0])
    if deal != ordered[0]:
        return deal
    for a in ordered:
        if a.owner in (-1, v.p):
            return a
        if rental(g, v, a):
            return replace(a, cost=g.logs[-1]["offer"])
    raise ValueError("Work should always be available")
