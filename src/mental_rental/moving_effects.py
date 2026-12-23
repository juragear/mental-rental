"""Moving Out activation and placement resolvers for staged turns."""

from __future__ import annotations
from dataclasses import replace

from .moving_five import reworked, options, value, execute
from .moving import (
    Game,
    SEATS,
    ROOMS,
    ROOM_ORDER,
    CLEAN_HOUSE,
    WEEKLY_EXHAUST_VARIANTS,
    replace_plan,
    CARDS,
    ITEMS,
    STYLES,
    GARAGE_SALE_PAY,
    check,
    sell,
    order,
    pay,
    place,
    clean,
    view,
)
from .moving_policy import (
    View,
    slot_value,
    cost_item,
    legal,
    least,
    wanted,
    destinations,
    clean_rooms,
    hidden,
    power,
    EARN,
    GROW,
)


def best(v: View, rooms: list[int]) -> int:
    return max(rooms, key=lambda r: slot_value(v, r))


def bonus(g: Game, p: int, only: str = "", room: int = -1, exclude: int = -1) -> bool:
    v = view(g, p)
    rooms = [
        r
        for r, s in enumerate(v.needs)
        if s in v.hand
        and (not only or s == only)
        and (room < 0 or room == r)
        and r != exclude
    ]
    if not rooms:
        return False
    r = best(v, rooms)
    place(g, p, r, v.needs[r])
    return True


def _placed_room(g: Game, start: int) -> int:
    for event in g.logs[start:]:
        if event["event"] == "place":
            return ROOMS.index(event["room"])
    return -1


def option(g: Game, p: int) -> int:
    rooms = g.cleanable()
    return next(r for r in ROOM_ORDER if r in rooms)


def peek(g: Game, p: int, q: int) -> None:
    if g.hands[q]:
        s = g.rng.choice(g.hands[q])
        g.notes[p].append(s)
        g.record(p, "peek", target=q, item=s)


def arrange(g: Game, p: int, n: int, keep: int) -> None:
    v = view(g, p)
    items = g.raw(n)
    items.sort(key=lambda s: (s in v.needs, s not in v.hand), reverse=True)
    g.hands[p].extend(items[:keep])
    g.deck.extend(items[keep:])
    g.record(p, "arrange", items=items, kept=keep)


def _earn_clean_house(g: Game, p: int, n: int) -> bool:
    if g.variant != CLEAN_HOUSE or n not in (4, 18):
        return False
    if n == 4:
        g.earn(p, 9)
        g.draw(p)
        return True
    g.earn(p, 12 if len(g.dirty()) >= 2 else 10)
    return True


def earn(
    g: Game,
    p: int,
    n: int,
    q: int,
    discarded: tuple[str, str] | None = None,
    room: int | None = None,
) -> None:
    v = view(g, p)
    s = cost_item(v, f"{n}E")
    if s and n not in (9, 13, 16, 17):
        g.discard(p, s)
    if _earn_clean_house(g, p, n):
        return
    g.earn(p, EARN[n - 1] if n not in (12, 13, 14) else {12: 8, 13: 6, 14: 8}[n])
    if n == 19 and g.variant in GARAGE_SALE_PAY:
        g.earn(p, GARAGE_SALE_PAY[g.variant] - EARN[n - 1])
    if n == 1:
        g.earn(q, 2)
    if n in (3, 17):
        peek(g, p, q)
    if n in (5, 11, 16):
        g.draw(p)
    if n in (6, 18):
        r = (
            room
            if room is not None
            else next(i for i in ROOM_ORDER if i in clean_rooms(v))
        )
        g.rooms[r].dirty = True
        g.record(p, "mess", room=r)
    if n == 7:
        g.draw(q)
    if n in (9, 15):
        g.draw(p, 2)
    if n == 10:
        g.earn(p, len(v.needs) - len(v.dirty))
    if n == 12:
        ask = wanted(v) or g.rng.choice(ITEMS)
        for other in order(p + 1)[:3]:
            if ask in g.hands[other] and g.ip[p] < 15:
                g.earn(p, 2)
                g.earn(other, 2)
                g.record(other, "show", item=ask)
                break
    if n == 13:
        for other in order(p + 1)[:3]:
            if g.cash[other] >= 6 and g.ip[other] < 15 and g.ip[p] < 15:
                pay(g, other, p, 2)
                g.ip[other] += 1
                g.record(other, "lesson", teacher=p)
                break
    if n == 14:
        xs = g.raw(1)
        if xs and xs[0] in v.needs:
            g.earn(p, 4)
        g.waste.extend(xs)
    if n == 19:
        for i in range(2):
            g.discard(p, discarded[i] if discarded else least(view(g, p)))


def grow(g: Game, p: int, n: int, q: int) -> None:
    v = view(g, p)
    s = cost_item(v, f"{n}G")
    if s and n != 10:
        g.discard(p, s)
    gain = int(GROW[n - 1])
    if n in (1, 15):
        arrange(g, p, 2 if n == 1 else 3, 0)
    if n in (2, 9, 20):
        g.draw(p)
    if n == 3:
        guess = g.notes[p][-1] if g.notes[p] else g.rng.choice(ITEMS)
        actual = g.rng.choice(g.hands[q]) if g.hands[q] else ""
        gain = 3 if guess == actual else 1
        g.record(p, "guess", guess=guess, actual=actual)
    if n in (4, 11, 18):
        g.earn(p, {4: 2, 11: 6, 18: 4}[n])
    if n in (5, 18):
        clean(g, p, option(g, p))
    if n == 6:
        g.earn(p, -4)
    if n in (6, 16) and not g.dirty():
        g.draw(p, 2)
    if n == 7:
        g.ip[q] += 1
    if n == 8:
        sell(g, q, p, least(v), 0)
    if n == 10:
        bonus(g, p, "Microphone")
    if n == 12:
        guess = max(0, 8 + 8 * g.week - 9 * (g.week - 1))
        gain = 3 if g.cash[q] == guess else 1
        g.record(p, "cash_guess", guess=guess, actual=g.cash[q])
    if n == 13:
        g.earn(p, -3)
        g.draw(q)
    if n == 14:
        xs = g.raw(2)
        gain = 3 if set(xs).intersection(v.needs) else 0
        g.waste.extend(xs)
    if n == 17:
        gain += int("Camera" in v.hand)
    if n == 19:
        for _ in range(3):
            item = least(v)
            g.discard(p, item)
            v = replace(v, hand=tuple(s for s in v.hand if s != item))
    if n == 20:
        pay(g, p, q, 4)
    g.ip[p] += gain


def swap(g: Game, p: int, n: int) -> None:
    v = view(g, p)
    for q in order(p + 1)[:3]:
        w = view(g, q)
        if not w.hand or (v.points[p] >= 15 and w.points[q] < 15):
            continue
        s = least(v)
        t = wanted(v) if n == 7 and wanted(v) in w.hand else least(w)
        if n == 7 and t in w.needs and s not in w.needs:
            continue
        g.hands[q].remove(t)
        g.hands[p].remove(s)
        g.hands[p].append(t)
        g.hands[q].append(s)
        g.record(p, "swap", target=q, gave=s, got=t)
        if n == 7:
            g.draw(p)
            g.draw(q)
        bonus(g, p, t if n == 8 else "")
        break


def request(g: Game, p: int, n: int, q: int) -> None:
    v = view(g, p)
    choices = ["Pizza", "Drinks", "Popcorn"] if n == 11 else ITEMS
    s = wanted(v)
    if s not in choices:
        s = g.rng.choice(choices)
    w = view(g, q)
    gives = (
        s in w.hand and (w.hand.count(s) > 1 or s not in w.needs) and v.points[p] < 15
    )
    if gives:
        sell(g, p, q, s, 2 if n == 17 else 0)
    elif n == 12:
        g.notes[p].extend(w.hand)
        g.record(p, "show_hand", target=q, hand=w.hand)
    else:
        g.draw(p, 2)
    if n != 17 or gives:
        bonus(g, p, s if n == 17 else "")


def auction(g: Game, p: int, n: int) -> None:
    v = view(g, p)
    s = least(v)
    claim = s
    if n == 14 and g.rng.random() < STYLES[p].bluff:
        claim = next((x for x in v.needs if x and x != s), s)
    for q in order(p + 1)[:3]:
        w = view(g, q)
        if claim in w.needs and claim not in w.hand and w.funds >= 5:
            g.record(p, "offer", claim=claim, false=claim != s, target=q)
            sell(g, q, p, s, 2)
            if n == 14:
                g.draw(p, 3)
            else:
                bonus(g, p)
            return
    g.draw(p, 1 if n == 14 else 2)


def leverage(g: Game, p: int, n: int, q: int, room: int | None = None) -> None:
    v = view(g, p)
    if n in (2, 9, 20):
        target = room if room is not None else best(v, destinations(v, f"{n}L"))
        place(g, p, target, cost_item(v, f"{n}L"), True)
    elif n in (3, 18):
        g.discard(p, cost_item(v, f"{n}L"))
        g.steal(p, q, 2 if n == 3 else 1)
        if n == 18:
            replace_plan(g, clean_rooms(v)[0])
    elif n in (4, 14):
        auction(g, p, n)
    elif n == 5:
        arrange(g, p, 5, 2)
    elif n in (6, 19):
        r = option(g, p)
        clean(g, p, r)
        if n == 6:
            bonus(g, p, room=r)
        else:
            g.draw(p, 2)
            g.draw(q, 2)
    elif n in (7, 8):
        swap(g, p, n)
    elif n == 10:
        for other in order(p + 1)[:3]:
            start = len(g.logs)
            if bonus(g, other):
                exclude = _placed_room(g, start) if g.variant == CLEAN_HOUSE else -1
                bonus(g, p, exclude=exclude)
                break
    elif n in (11, 12, 17):
        request(g, p, n, q)
    elif n == 13:
        for other in order(p + 1)[:3]:
            w = view(g, other)
            if hidden(w):
                a, b = hidden(v)[0], hidden(w)[0]
                g.owns[p].remove(a)
                g.owns[other].remove(b)
                g.owns[p].append(b)
                g.owns[other].append(a)
                for known in g.private:
                    known.difference_update({(p, a), (other, b)})
                g.record(p, "ability_swap", target=other, gave=a, got=b)
                break
    elif n == 15:
        r = clean_rooms(v)[0]
        replace_plan(g, r)
        bonus(g, p, room=r)
    elif n == 16:
        s = g.waste.pop()
        g.hands[p].append(s)
        bonus(g, p, s)
    else:
        raise ValueError("Unsupported leverage")


def _check_activation(
    g: Game,
    p: int,
    k: str,
    owner: int,
    fee: int,
    recipient: int | None,
    discarded: tuple[str, str] | None,
    copied: str | None,
    room: int | None,
) -> None:
    check(recipient is None or (recipient in SEATS and recipient != p and k == "7E"))
    check(p in SEATS and owner in SEATS and k in g.owns[owner])
    if g.variant in WEEKLY_EXHAUST_VARIANTS:
        check(k not in g.exhausted)
    if room is not None:
        check(k in ("6E", "18E", "9L") and room in destinations(view(g, p), k))
    if discarded:
        hand = g.hands[p].copy()
        check(k == "19E" or copied == "19E")
        for item in discarded:
            check(item in hand)
            hand.remove(item)
    check(
        (owner == p and fee == 0)
        or (owner != p and (k in g.seen or (owner, k) in g.private[p]))
    )


def activate(
    g: Game,
    p: int,
    k: str,
    owner: int,
    fee: int = 0,
    *,
    recipient: int | None = None,
    discarded: tuple[str, str] | None = None,
    copied: str | None = None,
    room: int | None = None,
) -> None:
    _check_activation(g, p, k, owner, fee, recipient, discarded, copied, room)
    if p != owner:
        pay(g, p, owner, fee)
    g.seen.add(k)
    v = view(g, p)
    check(legal(v, k))
    use = k
    if k == "1L":
        copies = [c for q, c in v.revealed if q != p and c[-1] != "L" and legal(v, c)]
        check(bool(copies))
        check(copied is None or copied in copies)
        use = copied if copied is not None else max(copies, key=lambda c: power(v, c))
    if g.variant in WEEKLY_EXHAUST_VARIANTS:
        g.exhausted.add(k)
    n = int(use[:-1])
    q = (max if use in ("3L", "18L", "3G", "12G", "12L") else min)(
        order(p + 1)[:3], key=g.ip.__getitem__
    )
    if recipient is not None:
        q = recipient
    g.record(
        p,
        "activate",
        card=k,
        ability=CARDS[k]["Ability"],
        owner=owner,
        fee=fee,
        effect=use,
    )
    if reworked(v, use):
        five_effect(g, p, use, q)
    elif use.endswith("E"):
        earn(g, p, n, q, discarded, room)
    elif use.endswith("G"):
        grow(g, p, n, q)
    else:
        leverage(g, p, n, q, room)


def five_effect(g: Game, p: int, k: str, q: int) -> None:
    v = view(g, p)
    m = max(options(v, k), key=lambda a: value(v, k, a))
    if k == "20G" and v.sponsored_item:
        sponsored_placement(g, v, m.room, m.item)
        return
    if k == "20G":
        willing = willing_guests(g, v, m.room)
        if not willing:
            g.record(p, "declined", card=k)
            return
        q = willing[0]
    execute(g, p, k, m, q)
    if k == "5G":
        bonus(g, p, room=m.room)
    elif k == "11G":
        bonus(g, p, m.item)
    elif k == "8G":
        start = len(g.logs)
        placed = bonus(g, p)
        exclude = _placed_room(g, start) if placed and g.variant == CLEAN_HOUSE else -1
        bonus(g, q, exclude=exclude)
    elif k == "20G":
        if bonus(g, q, room=m.room) or not v.partner_act:
            bonus(g, p, room=m.room)


def willing_guests(g: Game, host: View, room: int) -> list[int]:
    guests = [view(g, p) for p in order(host.p + 1)[:3]]
    if host.partner_act:
        return [guest.p for guest in guests if guest.needs[room] in guest.hand]
    return [guest.p for guest in guests if any(s in guest.hand for s in host.needs)]


def sponsored_placement(g: Game, host: View, room: int, item: str) -> None:
    for q in order(host.p + 1)[:3]:
        donor = view(g, q)
        if item not in donor.hand or donor.room_title_holders[room] == q:
            continue
        move = next(
            m for m in options(host, "20G") if m.room == room and m.item == item
        )
        execute(g, host.p, "20G", move, q)
        place(g, host.p, room, item)
        return
    g.draw(host.p)
    g.record(host.p, "declined", card="20G")
