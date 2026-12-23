"""Local policy tournament. Public offers precede private commitments."""

from .moving import (
    Game,
    VERSION,
    SEATS,
    ROOM_ORDER,
    STYLES,
    RESET,
    ABILITY_CAP,
    FOLLOW_UP_VARIANTS,
    FREE_OPENER_VARIANTS,
    followup_allowed,
    matching,
    needed_item,
    retire_ability,
    salvage,
    ROOMS,
    view,
    setup,
    check,
    order,
    inspect_rent,
    sell,
    pay,
    clean_shift,
    host_activity,
    prepare_activity,
    place,
    audit,
    bill,
    snapshot,
)
from .moving_policy import (
    cleanup_value,
    Choice,
    View,
    evaluate,
    least,
    legal,
    dollar,
    power,
    slot_value,
    pledge,
    commit,
)
from .moving_effects import activate, best
from .moving_plan import choose, memory, route, target


def quote(w: View, buyer: int, item: str, roll: float) -> int:
    if item not in w.hand:
        return -1
    a = STYLES[w.p]
    if roll < a.bluff and w.hand.count(item) == 1:
        return -1
    penalty = int(min(3, w.short[buyer]) * a.trust)
    leader = int(w.points[buyer] >= 13)
    return 2 + a.markup + penalty + leader - int(w.hand.count(item) > 1)


def shop(g: Game, p: int, act: Choice) -> Choice:
    v = view(g, p)
    rooms = [r for r, s in enumerate(v.needs) if s and s not in v.hand]
    if not rooms or v.funds < 2:
        return act
    r = best(v, rooms)
    score = slot_value(v, r)
    if score < act.score - 0.25:
        return act
    s = v.needs[r]
    limit = min(v.funds, int((score - act.score + 0.65) / dollar(v)))
    if limit < 2:
        return act
    bids = []
    g.record(p, "ask", item=s, room=ROOMS[r], limit=limit)
    for q in order(p + 1)[:3]:
        w = view(g, q)
        price = quote(w, p, s, g.rng.random())
        g.record(
            q, "quote", buyer=p, price=price, item=s, bluff=price < 0 and s in w.hand
        )
        if price >= 0:
            bids.append((price, q))
    if not bids:
        return act
    price, q = min(bids)
    if price > limit:
        ok = price == limit + 1 and not v.short[p] and v.points[p] < 13
        g.record(p, "counter", seller=q, offer=limit, accepted=ok)
        if not ok:
            return act
        price = limit
    sell(g, p, q, s, price)
    return Choice(score, "play", r)


def cleaning(g: Game, p: int, act: Choice) -> Choice:
    if not g.cleanable() or act.kind == "clean":
        return act
    v = view(g, p)
    room = max(
        (r for r in ROOM_ORDER if r in v.cleanable), key=lambda r: cleanup_value(v, r)
    )
    base = cleanup_value(v, room)
    need = max(1, round((act.score - base) / dollar(v) + 0.5))
    if need > 6:
        return act
    sponsors: list[tuple[int, int]] = []
    for q in order(p + 1)[:3]:
        w = view(g, q)
        willingness = (
            1
            + int(w.strikes > 0)
            + int(w.funds >= 14)
            - int(w.short[p] * STYLES[q].trust)
        )
        fee = min(
            max(0, willingness), max(0, w.funds - 8), need - sum(f for _, f in sponsors)
        )
        if fee:
            sponsors.append((q, fee))
    accepted = sum(f for _, f in sponsors) == need
    g.record(p, "chore_offer", fee=need, accepted=accepted, sponsors=sponsors)
    if not accepted:
        return act
    for q, cost in sponsors:
        pay(g, q, p, cost)
    return Choice(base, "clean", room)


def search(g: Game, p: int) -> None:
    v = view(g, p)
    needs = [matching(g, r) for r in range(len(v.needs))]
    check(any(needs) and not any(s in v.hand for picks in needs for s in picks))
    n = 0
    while g.deck or g.waste:
        g.draw(p)
        n += 1
        s = g.hands[p][-1]
        rooms = [r for r, picks in enumerate(needs) if s in picks]
        if rooms:
            r = best(v, rooms)
            g.record(p, "found", count=n)
            place(g, p, r, s)
            return
    g.earn(p, 8)
    g.record(p, "fallback")


def follow_ability(g: Game, p: int, start: int) -> None:
    if g.variant not in FOLLOW_UP_VARIANTS or not followup_allowed(g, p, start):
        return
    v = view(g, p)
    choices = [
        r
        for r, item in enumerate(v.needs)
        if item in v.hand and (not v.opening_only or not v.slots[r])
    ]
    if choices:
        h = memory(g, p)
        r = max(choices, key=lambda r: route(v, r, h)[0])
        place(g, p, r, v.needs[r], victim=target(v, h) if r == 1 else None)


def trim_abilities(g: Game) -> None:
    cap = ABILITY_CAP.get(g.variant)
    if cap is None:
        return
    for seat in SEATS:
        while len(g.owns[seat]) > cap:
            v = view(g, seat)
            drop = min(
                g.owns[seat],
                key=lambda k: (
                    power(v, k) if legal(v, k) else 0.0,
                    k not in g.exhausted,
                ),
            )
            retire_ability(g, seat, drop)


def turn(g: Game, p: int) -> Game:
    check(p in SEATS and not g.result)
    t = g.clone()
    t.record(p, "turn")
    v = view(t, p)
    actions = evaluate(v, t.rng)
    smart = t.variant != VERSION
    act = choose(t, v, actions) if smart else shop(t, p, actions[0])
    if t.logs[-1]["event"] not in ("sale", "rental") or (
        t.logs[-1]["event"] == "rental" and not t.logs[-1]["accepted"]
    ):
        act = cleaning(t, p, act)
    start = len(t.logs)
    if act.kind == "work":
        t.earn(p, 8)
    elif act.kind == "activate":
        activate(t, p, act.card, act.owner, act.cost)
    elif act.kind == "play":
        victim = None
        if smart:
            h = memory(t, p)
            current = view(t, p)
            _, follow = route(current, act.room, h)
            if follow:
                t.record(
                    p,
                    "plan",
                    room=ROOMS[act.room],
                    item=follow,
                    slot=current.slots[act.room] + 2,
                    changed=actions[0].kind != "play" or actions[0].room != act.room,
                )
            if act.room == 1:
                victim = target(current, h)
        place(t, p, act.room, needed_item(t, p, act.room), victim=victim)
    elif act.kind == "host":
        host_activity(t, p, act.room)
    elif act.kind == "prepare":
        current = view(t, p)
        victim = target(current, memory(t, p)) if act.room == 1 else None
        prepare_activity(t, p, act.room, victim)
    elif act.kind == "clean":
        clean_shift(t, p, act.room)
        if t.variant == RESET:
            salvage(t, p)
    elif act.kind == "search":
        search(t, p)
    else:
        raise ValueError(act)
    if act.kind == "activate" or t.variant in FREE_OPENER_VARIANTS:
        follow_ability(t, p, start)
    while len(t.hands[p]) > 7:
        t.discard(p, least(view(t, p)))
    trim_abilities(t)
    t.record(p, "end", action=act.kind, **snapshot(t))
    audit(t)
    return t


def rent_phase(g: Game) -> Game:
    t = g.clone()
    due = bill(t)
    offers = [pledge(view(t, i), due // 4) for i in SEATS]
    initial = offers.copy()
    # With visible money the table can ask the richest housemate first.
    speakers = list(order(t.opener))
    balances = view(t, t.opener).balances
    if balances:
        speakers.sort(key=lambda i: balances[i] - offers[i], reverse=True)
    for i in speakers:
        gap = due - sum(offers)
        if gap <= 0:
            break
        v = view(t, i)
        limit = (
            v.escape_cash if v.points[i] >= v.goal and v.funds >= v.escape_cash else 0
        )
        spare = max(0, v.funds - offers[i] - limit)
        urgent = v.strikes == v.strike_limit - 1 or v.week == v.last_week
        topup = min(gap, spare, gap if urgent else 4)
        if topup and (urgent or t.rng.random() > STYLES[i].risk):
            offers[i] += topup
    t.record(-1, "talk", initial=initial, offers=offers, bill=due)
    paid = [commit(view(t, p), offers, due, t.rng) for p in SEATS]
    t = inspect_rent(t, paid, offers)
    audit(t)
    return t


def play(seed: int, variant: str = VERSION) -> Game:
    g = setup(seed, variant)
    while not g.result:
        for p in order(g.opener) * 2:
            g = turn(g, p)
        g = rent_phase(g)
    return g
