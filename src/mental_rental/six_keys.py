"""Mental Rental 06.x Six Keys — streamlined core engine and bot policy."""

from __future__ import annotations

from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from random import Random

from .moving import CARDS, ITEMS, NAMES, ROOMS, SLOTS, check
from .six_keys_events import (
    active_key_cost,
    deal_season,
    event_hand_limit,
    event_late_fee,
    event_rent_bill,
    event_wipe_messes,
    event_work_mods,
    keys_blocked,
    on_finish_event,
    resolve_rent_events,
    start_week_event,
)

VERSION_060 = "six-keys-06.0"
VERSION_061 = "six-keys-06.1"
VERSION_062 = "six-keys-06.2"
VERSION_063 = "six-keys-06.3"
VERSION_064 = "six-keys-06.4"
VERSION_065 = "six-keys-06.5"
VERSION_066 = "six-keys-06.6"
VERSION_067 = "six-keys-06.7"
VERSION = "six-keys-06.8"
STRIKE_LIMIT = 3
MAX_WEEKS = 6
NOTICE_KEYS = 3
WIPE_MESSES = 3
START_CASH = {
    VERSION_060: 8,
    VERSION_061: 8,
    VERSION_062: 3,
    VERSION_063: 3,
    VERSION_064: 3,
    VERSION_065: 3,
    VERSION_066: 3,
    VERSION_067: 3,
    VERSION: 3,
}
RENT_BILLS = {
    VERSION_060: 32,
    VERSION_061: 32,
    VERSION_062: 10,
    VERSION_063: 10,
    VERSION_064: 10,
    VERSION_065: 10,
    VERSION_066: 10,
    VERSION_067: 10,
    VERSION: 10,
}
RENT_BILL = RENT_BILLS[VERSION]
WORK_CASH = {
    VERSION_060: 8,
    VERSION_061: 5,
    VERSION_062: 1,
    VERSION_063: 1,
    VERSION_064: 1,
    VERSION_065: 1,
    VERSION_066: 1,
    VERSION_067: 1,
    VERSION: 1,
}
GARAGE_BONUS = {
    VERSION_060: 4,
    VERSION_061: 4,
    VERSION_062: 1,
    VERSION_063: 1,
    VERSION_064: 1,
    VERSION_065: 1,
    VERSION_066: 1,
    VERSION_067: 1,
    VERSION: 1,
}
WORK_DRAWS = 2
LOUNGE_BONUS = 1
BUILD_PAY: dict[str, tuple[int, int, int]] = {
    VERSION_060: (0, 0, 6),
    VERSION_061: (7, 9, 0),
    VERSION_062: (2, 3, 0),
    VERSION_063: (2, 3, 0),
    VERSION_064: (2, 3, 0),
    VERSION_065: (3, 2, 0),
    VERSION_066: (3, 2, 0),
    VERSION_067: (3, 2, 0),
    VERSION: (3, 2, 0),
}
HAND_LIMIT: dict[str, int] = {
    VERSION_061: 6,
    VERSION_062: 6,
    VERSION_063: 6,
    VERSION_064: 6,
    VERSION_065: 6,
    VERSION_066: 6,
    VERSION_067: 6,
    VERSION: 6,
}
ITEM_COPIES: dict[str, int] = {
    VERSION_060: 6,
    VERSION_061: 6,
    VERSION_062: 5,
    VERSION_063: 5,
    VERSION_064: 5,
    VERSION_065: 5,
    VERSION_066: 5,
    VERSION_067: 5,
    VERSION: 5,
}
UNIQUE_EVENTS = frozenset(
    {
        VERSION_062,
        VERSION_063,
        VERSION_064,
        VERSION_065,
        VERSION_066,
        VERSION_067,
        VERSION,
    }
)
MAX_BUILD_PLAYS: dict[str, int] = {
    VERSION_060: 1,
    VERSION_061: 1,
    VERSION_062: 2,
    VERSION_063: 2,
    VERSION_064: 2,
    VERSION_065: 2,
    VERSION_066: 2,
    VERSION_067: 2,
    VERSION: 2,
}
GARDEN_TOP: dict[str, int] = {
    VERSION_062: 3,
    VERSION_063: 3,
    VERSION_064: 3,
    VERSION_065: 3,
    VERSION_066: 3,
    VERSION_067: 3,
    VERSION: 3,
}
FINAL_BID_TIEBREAK = frozenset(
    {
        VERSION_062,
        VERSION_063,
        VERSION_064,
        VERSION_065,
        VERSION_066,
        VERSION_067,
        VERSION,
    }
)
STRIKE_LATE_FEE: dict[str, int] = {
    VERSION_063: 2,
    VERSION_064: 3,
    VERSION_065: 3,
    VERSION_066: 3,
    VERSION_067: 3,
    VERSION: 3,
}
MAX_TRADE_COINS: dict[str, int] = {
    VERSION_063: 2,
    VERSION_064: 2,
    VERSION_065: 2,
    VERSION_066: 2,
    VERSION_067: 2,
    VERSION: 2,
}
MAX_RENT_BID: dict[str, int] = {VERSION_067: 10, VERSION: 10}
SEAT4_BONUS_VERSIONS = frozenset({VERSION_067, VERSION})
SINGLE_WILD_VERSIONS = frozenset({VERSION})
COIN_VERSIONS = frozenset(
    {
        VERSION_062,
        VERSION_063,
        VERSION_064,
        VERSION_065,
        VERSION_066,
        VERSION_067,
        VERSION,
    }
)
HIDDEN_COINS = frozenset({VERSION_064, VERSION_065, VERSION_066, VERSION_067, VERSION})
CHOOSE_OPENER = frozenset({VERSION_064, VERSION_065, VERSION_066, VERSION_067, VERSION})
LANDLORD_BONUS_KEY = frozenset({VERSION_065, VERSION_066, VERSION_067, VERSION})
UNIFIED_FINAL_SHORTFALL = frozenset({VERSION_065, VERSION_066, VERSION_067, VERSION})
EVENT_DECK_VERSIONS = frozenset({VERSION_066, VERSION_067, VERSION})
SCALABLE_VERSIONS = frozenset(
    {VERSION_063, VERSION_064, VERSION_065, VERSION_066, VERSION_067, VERSION}
)
PLAYER_COUNTS = frozenset({2, 3, 4})
PLAYER_ROOMS: dict[int, tuple[str, ...]] = {
    2: ("Lounge", "Kitchen", "Garage", "Laundry"),
    3: ("Lounge", "Kitchen", "Garage", "Laundry", "Bathroom"),
    4: ROOMS,
}
PLAYER_TURNS: dict[int, int] = {2: 3, 3: 2, 4: 2}
PLAYER_WIPES: dict[int, int] = {2: 2, 3: 2, 4: WIPE_MESSES}
PLAYER_RENT_063: dict[int, int] = {2: 7, 3: 8, 4: RENT_BILLS[VERSION]}

KEY_POWERS: dict[str, str] = {
    "Garage": "Your Work action pays 2 Coins instead of 1 (double pay).",
    "Lounge": "Your Work action draws 3 items instead of 2.",
    "Garden": "Once/week when you Build, play a matching item from the top 3 cards of the discard pile.",
    "Kitchen": "Once/week on your turn, swap 1 hand item for a random item from a rival.",
    "Laundry": "Once/week when you Build, treat any item in your hand as wild.",
    "Bathroom": "Once/week on Rent Day, peek at one rival's locked rent dial before locking yours.",
}

WEEKLY_KEYS = frozenset({"Kitchen", "Laundry", "Bathroom", "Garden"})
PlaySpec = tuple[str, bool, str]


@dataclass
class KeyRoom:
    card: str
    placed: list[str] = field(default_factory=list)
    credited: list[str] = field(default_factory=list)
    dirty: bool = False

    def remaining(self) -> tuple[str, ...]:
        if self.dirty or not self.card:
            return ()
        needs = [CARDS[self.card][slot] for slot in SLOTS]
        for item in self.credited:
            needs.remove(item)
        return tuple(needs)


@dataclass
class SixKeysGame:
    rng: Random
    deck: list[str]
    stack: list[str]
    rooms: list[KeyRoom]
    hands: list[list[str]]
    opener: int
    cash: list[int] = field(default_factory=lambda: [START_CASH[VERSION]] * 4)
    keys: dict[str, int] = field(default_factory=dict)
    used_keys: set[str] = field(default_factory=set)
    waste: list[str] = field(default_factory=list)
    week: int = 1
    last_week: int = MAX_WEEKS
    strikes: int = 0
    income: int = 0
    result: str = ""
    version: str = VERSION
    players: int = 4
    room_names: tuple[str, ...] = ROOMS
    event_deck: list[str] = field(default_factory=list)
    active_event: str = ""
    worked_week: set[int] = field(default_factory=set)
    finished_rooms_week: list[int] = field(default_factory=list)
    diy_used: set[int] = field(default_factory=set)
    sale_used: set[int] = field(default_factory=set)
    exposed_seats: set[int] = field(default_factory=set)
    logs: list[dict[str, object]] = field(default_factory=list)

    def seats(self) -> tuple[int, ...]:
        return tuple(range(self.players))

    def turns_per_player(self) -> int:
        return PLAYER_TURNS[self.players]

    def wipe_messes(self) -> int:
        return event_wipe_messes(self, PLAYER_WIPES[self.players])

    def rent_bill(self) -> int:
        base = (
            PLAYER_RENT_063[self.players]
            if self.version in SCALABLE_VERSIONS
            else RENT_BILLS[self.version]
        )
        return event_rent_bill(self, base)

    def clone(self) -> SixKeysGame:
        return deepcopy(self, {id(self.logs): self.logs.copy()})

    def record(self, seat: int, event: str, **facts: object) -> None:
        self.logs.append(dict(week=self.week, seat=seat, event=event, **facts))

    def key_counts(self) -> list[int]:
        return [sum(owner == p for owner in self.keys.values()) for p in self.seats()]

    def dirty_rooms(self) -> list[int]:
        return [i for i, room in enumerate(self.rooms) if room.dirty]

    def garden_pool(self) -> list[str]:
        top = GARDEN_TOP.get(self.version)
        return self.waste[-top:] if top is not None else list(self.waste)

    def earn(self, p: int, amount: int) -> None:
        check(p in self.seats() and self.cash[p] + amount >= 0)
        self.cash[p] += amount
        self.income += amount

    def draw(self, p: int, count: int = 1) -> list[str]:
        got: list[str] = []
        for _ in range(count):
            if not self.deck and self.waste:
                self.deck, self.waste = self.waste, []
                self.rng.shuffle(self.deck)
            if self.deck:
                got.append(self.deck.pop())
        self.hands[p].extend(got)
        self.record(p, "draw", items=got)
        return got

    def discard(self, p: int, item: str) -> None:
        check(p in self.seats() and item in self.hands[p])
        self.hands[p].remove(item)
        self.waste.append(item)
        self.record(p, "discard", item=item)


def seat_order(opener: int, players: int) -> list[int]:
    return [(opener + i) % players for i in range(players)]


def _event_deck(version: str) -> list[str]:
    if version in UNIQUE_EVENTS:
        return [f"{i}E" for i in range(1, 21)]
    return list(CARDS)


def setup(seed: int, version: str = VERSION, players: int = 4) -> SixKeysGame:
    check(version in WORK_CASH and players in PLAYER_COUNTS)
    if players != 4:
        check(version in SCALABLE_VERSIONS)
    rng = Random(seed)
    deck = ITEMS * ITEM_COPIES[version]
    stack = _event_deck(version)
    rng.shuffle(deck)
    rng.shuffle(stack)
    room_names = PLAYER_ROOMS[players]
    rooms = [KeyRoom(stack.pop()) for _ in room_names]
    hands = [[deck.pop() for _ in range(5)] for _ in range(players)]
    start = [START_CASH[version]] * players
    game = SixKeysGame(
        rng,
        deck,
        stack,
        rooms,
        hands,
        seed % players,
        cash=start,
        version=version,
        players=players,
        room_names=room_names,
    )
    game.record(
        -1, "setup", seed=seed, version=version, players=players, opener=game.opener
    )
    if version in SEAT4_BONUS_VERSIONS and players == 4:
        last_seat = (game.opener + 3) % 4
        game.earn(last_seat, 1)
    if version in EVENT_DECK_VERSIONS:
        game.event_deck = deal_season(rng, MAX_WEEKS)
        start_week_event(game, auto_choices=True)
    return game


def pay(g: SixKeysGame, sender: int, recipient: int, amount: int) -> None:
    seats = g.seats()
    check(
        sender in seats
        and recipient in seats
        and sender != recipient
        and type(amount) is int
        and 0 <= amount <= g.cash[sender]
    )
    g.cash[sender] -= amount
    g.cash[recipient] += amount


def has_key(
    g: SixKeysGame, p: int, room_name: str, rented: set[str] | None = None
) -> bool:
    if keys_blocked(g):
        return False
    return g.keys.get(room_name) == p or (rented is not None and room_name in rented)


def work(g: SixKeysGame, p: int, *, rented: set[str] | None = None) -> SixKeysGame:
    check(p in g.seats() and not g.result)
    t = g.clone()
    ev_cash, ev_draw = event_work_mods(t)
    base = WORK_CASH[t.version] + ev_cash
    bonus = GARAGE_BONUS[t.version] if has_key(t, p, "Garage", rented) else 0
    draws = (
        WORK_DRAWS + ev_draw + (LOUNGE_BONUS if has_key(t, p, "Lounge", rented) else 0)
    )
    t.earn(p, base + bonus)
    t.draw(p, draws)
    t.worked_week.add(p)
    t.record(p, "work", cash=base + bonus, draws=draws)
    return t


def garage_sale(g: SixKeysGame, p: int, item: str) -> SixKeysGame:
    check(
        p in g.seats()
        and not g.result
        and g.active_event == "EV03"
        and p not in g.sale_used
        and item in g.hands[p]
    )
    t = g.clone()
    t.sale_used.add(p)
    t.discard(p, item)
    t.earn(p, 2)
    t.record(p, "garage_sale", item=item, cash=2)
    return t


def _remove_from_top(waste: list[str], item: str, top: int | None) -> None:
    start = max(0, len(waste) - top) if top is not None else 0
    for idx in range(len(waste) - 1, start - 1, -1):
        if waste[idx] == item:
            waste.pop(idx)
            return
    raise ValueError(f"{item} not in discard pool")


def _apply_play(
    t: SixKeysGame,
    p: int,
    room: KeyRoom,
    spec: PlaySpec,
    rented: set[str] | None,
) -> tuple[str, str, bool]:
    item, from_discard, as_item = spec
    credited = as_item or item
    check(credited in room.remaining())
    if from_discard:
        top = GARDEN_TOP.get(t.version)
        check(not as_item and has_key(t, p, "Garden", rented))
        if top is not None:
            check("Garden" not in t.used_keys)
            t.used_keys.add("Garden")
        cost = active_key_cost(t)
        if cost:
            check(t.cash[p] >= cost)
            t.earn(p, -cost)
        _remove_from_top(t.waste, item, top)
    else:
        check(item in t.hands[p])
        if credited != item:
            if t.active_event == "EV06" and p not in t.diy_used:
                t.diy_used.add(p)
            else:
                check(has_key(t, p, "Laundry", rented) and "Laundry" not in t.used_keys)
                cost = active_key_cost(t)
                if cost:
                    check(t.cash[p] >= cost)
                    t.earn(p, -cost)
                t.used_keys.add("Laundry")
        t.hands[p].remove(item)
    room.placed.append(item)
    room.credited.append(credited)
    return item, credited, from_discard


def rush_build(
    g: SixKeysGame,
    p: int,
    room_idx: int,
    plays: list[PlaySpec],
    *,
    rented: set[str] | None = None,
) -> SixKeysGame:
    check(p in g.seats() and 0 <= room_idx < len(g.room_names) and not g.result)
    check(1 <= len(plays) <= MAX_BUILD_PLAYS[g.version])
    if g.version in SINGLE_WILD_VERSIONS and len(plays) > 1:
        check(all(not spec[2] or spec[2] == spec[0] for spec in plays))
    t = g.clone()
    room = t.rooms[room_idx]
    check(not room.dirty and bool(room.card) and len(room.placed) + len(plays) <= 3)
    activity = CARDS[room.card]["Activity"]
    start_len = len(room.placed)
    applied = [_apply_play(t, p, room, spec, rented) for spec in plays]
    step = len(room.placed)
    short_finish = t.active_event == "EV20" and start_len <= 1 and step == 2
    if short_finish:
        payout = 0
    elif t.active_event == "EV07" and step == 1:
        payout = 4
    else:
        payout = BUILD_PAY[t.version][step - 1]
    if payout:
        t.earn(p, payout)
    last_item, last_as, last_disc = applied[-1]
    t.record(
        p,
        "build",
        room=t.room_names[room_idx],
        item=last_item,
        items=[x[0] for x in applied],
        as_item=last_as,
        from_discard=any(x[2] for x in applied),
        step=step,
        count=len(applied),
        cash=payout,
        activity=activity,
    )
    if step == 3 or short_finish:
        _finish_room(t, p, room_idx)
    return t


def build(
    g: SixKeysGame,
    p: int,
    room_idx: int,
    item: str,
    *,
    from_discard: bool = False,
    as_item: str = "",
    rented: set[str] | None = None,
) -> SixKeysGame:
    return rush_build(g, p, room_idx, [(item, from_discard, as_item)], rented=rented)


def double_build(
    g: SixKeysGame,
    p: int,
    room1: int,
    spec1: PlaySpec,
    room2: int,
    spec2: PlaySpec,
    *,
    rented: set[str] | None = None,
) -> SixKeysGame:
    check(g.active_event == "EV08" and room1 != room2)
    t = rush_build(g, p, room1, [spec1], rented=rented)
    return rush_build(t, p, room2, [spec2], rented=rented)


def _finish_room(g: SixKeysGame, p: int, room_idx: int) -> None:
    room = g.rooms[room_idx]
    name = g.room_names[room_idx]
    previous = g.keys.get(name)
    g.keys[name] = p
    g.waste.extend(room.placed)
    finished_card = room.card
    g.stack.insert(0, finished_card)
    g.rooms[room_idx] = KeyRoom("", dirty=True)
    g.record(
        p,
        "finish",
        room=name,
        card=finished_card,
        activity=CARDS[finished_card]["Activity"],
        previous=previous,
    )
    if g.active_event:
        on_finish_event(g, p, previous)


def kitchen_swap(
    g: SixKeysGame,
    p: int,
    rival: int,
    give_item: str,
    *,
    rented: set[str] | None = None,
) -> tuple[SixKeysGame, str]:
    seats = g.seats()
    check(p in seats and rival in seats and p != rival and not g.result)
    check(has_key(g, p, "Kitchen", rented) and "Kitchen" not in g.used_keys)
    check(give_item in g.hands[p] and bool(g.hands[rival]))
    t = g.clone()
    cost = active_key_cost(t)
    if cost:
        check(t.cash[p] >= cost)
        t.earn(p, -cost)
    t.used_keys.add("Kitchen")
    got = t.rng.choice(t.hands[rival])
    t.hands[p].remove(give_item)
    t.hands[rival].remove(got)
    t.hands[p].append(got)
    t.hands[rival].append(give_item)
    t.record(p, "kitchen_swap", rival=rival, gave=give_item, got=got)
    return t, got


def _latest_key_order(logs: list[dict[str, object]], players: int) -> list[int]:
    last = [0] * players
    for idx, entry in enumerate(logs, start=1):
        if entry["event"] == "finish":
            seat = entry["seat"]
            assert isinstance(seat, int)
            last[seat] = idx
    return last


def _reset_board(g: SixKeysGame) -> bool:
    mess_count = len(g.dirty_rooms())
    full_wipe = mess_count >= g.wipe_messes()
    if full_wipe:
        for i, room in enumerate(g.rooms):
            g.waste.extend(room.placed)
            if room.card:
                g.stack.insert(0, room.card)
            g.rooms[i] = KeyRoom(g.stack.pop())
        g.record(-1, "house_wipe", messes=mess_count)
    else:
        for i in g.dirty_rooms():
            g.rooms[i] = KeyRoom(g.stack.pop())
            g.record(-1, "room_reset", room=g.room_names[i])
    g.used_keys.clear()
    return full_wipe


def _pick_winner(t: SixKeysGame, priority: list[int], paid: list[int]) -> str:
    counts = t.key_counts()
    if t.version in LANDLORD_BONUS_KEY:
        top_bid = max(paid)
        if top_bid > 0 and paid.count(top_bid) == 1:
            counts[paid.index(top_bid)] += 1
        if max(counts) <= 0:
            return "Timeout"
        scores = {p: (counts[p], t.cash[p]) for p in t.seats()}
        best = max(scores.values())
        winners = [NAMES[p] for p in t.seats() if scores[p] == best]
        return " & ".join(winners)
    if max(counts) <= 0:
        return "Timeout"
    if t.version in FINAL_BID_TIEBREAK:
        scores3 = {p: (counts[p], paid[p], t.cash[p]) for p in t.seats()}
        best3 = max(scores3.values())
        winners = [NAMES[p] for p in t.seats() if scores3[p] == best3]
        return " & ".join(winners)
    latest = _latest_key_order(t.logs, t.players)
    winner = max(priority, key=lambda p: (counts[p], t.cash[p], latest[p]))
    return NAMES[winner]


def _final_shortfall_result(t: SixKeysGame, paid: list[int]) -> str:
    if t.version in UNIFIED_FINAL_SHORTFALL:
        top_bid = max(paid)
        if top_bid > 0 and paid.count(top_bid) == 1:
            return NAMES[paid.index(top_bid)]
        return "Eviction"
    if t.players == 2 and paid[0] != paid[1]:
        return NAMES[0 if paid[0] > paid[1] else 1]
    return "Eviction"


def _advance_week(
    t: SixKeysGame,
    priority: list[int],
    paid: list[int],
    next_opener: int | None,
) -> None:
    if max(t.key_counts()) >= NOTICE_KEYS and t.week + 1 < t.last_week:
        t.last_week = t.week + 1
        if t.event_deck:
            t.event_deck = t.event_deck[:1]
        t.record(-1, "notice", final_week=t.last_week)
    _reset_board(t)
    t.week += 1
    if next_opener is not None:
        check(t.version in CHOOSE_OPENER and next_opener in t.seats())
        t.opener = next_opener
    else:
        t.opener = max(priority, key=paid.__getitem__)
    if t.version in EVENT_DECK_VERSIONS:
        start_week_event(t, auto_choices=True)


def inspect_rent(
    g: SixKeysGame,
    paid: list[int],
    pledged: list[int],
    *,
    next_opener: int | None = None,
) -> SixKeysGame:
    check(not g.result and len(paid) == len(pledged) == g.players)
    max_bid = MAX_RENT_BID.get(g.version)
    check(
        all(
            type(x) is int and 0 <= x <= g.cash[i] and (max_bid is None or x <= max_bid)
            for i, x in enumerate(paid)
        )
    )
    t = g.clone()
    bill = t.rent_bill()
    ok = sum(paid) >= bill
    for p in t.seats():
        t.cash[p] -= paid[p]
    if not ok:
        t.strikes += 1
        fee = event_late_fee(t, STRIKE_LATE_FEE.get(t.version, 0))
        if fee:
            fees = [min(t.cash[p], fee) for p in t.seats()]
            for p in t.seats():
                t.cash[p] -= fees[p]
            t.record(-1, "late_fee", fees=fees)
    if t.active_event:
        ev_notes = resolve_rent_events(t, paid, ok)
        if ev_notes:
            t.record(-1, "event_rent", notes=ev_notes)
    priority = seat_order((t.opener + 1) % t.players, t.players)
    if t.week == t.last_week and not ok:
        t.result = _final_shortfall_result(t, paid)
    elif t.strikes >= STRIKE_LIMIT:
        t.result = "Eviction"
    elif t.week == t.last_week:
        t.result = _pick_winner(t, priority, paid)
    t.record(
        -1,
        "rent",
        bill=bill,
        paid=paid.copy(),
        pledges=pledged.copy(),
        strikes=t.strikes,
        keys=t.key_counts(),
        cash=t.cash.copy(),
        result=t.result,
    )
    if not t.result:
        _advance_week(t, priority, paid, next_opener)
    return t


def audit(g: SixKeysGame) -> None:
    items = g.deck + g.waste + sum(g.hands, []) + sum((r.placed for r in g.rooms), [])
    cards = g.stack + [r.card for r in g.rooms if r.card]
    expected_items = Counter(ITEMS * ITEM_COPIES[g.version])
    check(
        Counter(items) == expected_items
        and sorted(cards) == sorted(_event_deck(g.version))
    )
    check(all(len(r.placed) == len(r.credited) <= 3 for r in g.rooms))
    check(min(g.cash) >= 0 and g.used_keys <= WEEKLY_KEYS)
    paid = 0
    for entry in g.logs:
        if entry["event"] == "rent":
            amounts = entry["paid"]
            assert isinstance(amounts, list)
            paid += sum(amounts)
        elif entry["event"] == "late_fee":
            fees = entry["fees"]
            assert isinstance(fees, list)
            paid += sum(fees)
    check(sum(g.cash) == g.players * START_CASH[g.version] + g.income - paid)


def _trim_hand(g: SixKeysGame, p: int) -> None:
    cap = event_hand_limit(g, HAND_LIMIT.get(g.version))
    if cap is None:
        return
    needs = {item for r in g.rooms for item in r.remaining()}
    while len(g.hands[p]) > cap:
        drop = min(g.hands[p], key=lambda s: (s in needs, -g.hands[p].count(s)))
        g.discard(p, drop)


def _build_candidates(
    g: SixKeysGame, p: int
) -> list[tuple[float, int, list[PlaySpec]]]:
    opts: list[tuple[float, int, list[PlaySpec]]] = []
    k_cost = active_key_cost(g)
    can_garden = (
        has_key(g, p, "Garden")
        and g.cash[p] >= k_cost
        and (g.version not in GARDEN_TOP or "Garden" not in g.used_keys)
    )
    pool = g.garden_pool() if can_garden else []
    can_wild = (
        has_key(g, p, "Laundry")
        and "Laundry" not in g.used_keys
        and g.cash[p] >= k_cost
    ) or (g.active_event == "EV06" and p not in g.diy_used)
    pays = BUILD_PAY[g.version]
    scale = 3.0 if g.version in COIN_VERSIONS else 1.0
    for i, room in enumerate(g.rooms):
        if room.dirty:
            continue
        needs, step = room.remaining(), len(room.placed)
        owner = g.keys.get(g.room_names[i])
        steal_bonus = 2.5 if owner not in (None, p) else 0.0
        for need in needs:
            val = 0.65 * pays[step] * scale + (6.5 + steal_bonus if step == 2 else 0.0)
            if need in g.hands[p]:
                opts.append((val, i, [(need, False, "")]))
            elif need in pool:
                opts.append((val + 1.0, i, [(need, True, "")]))
            elif can_wild and step == 2 and g.hands[p]:
                spare = min(g.hands[p], key=lambda s: g.hands[p].count(s))
                opts.append((val - 0.5, i, [(spare, False, need)]))
        if MAX_BUILD_PLAYS[g.version] >= 2 and step in (0, 1):
            rush_wild = can_wild and g.version not in SINGLE_WILD_VERSIONS
            _add_rush_options(opts, g, p, i, needs, step, pool, rush_wild, steal_bonus)
    return opts


def _add_rush_options(
    opts: list[tuple[float, int, list[PlaySpec]]],
    g: SixKeysGame,
    p: int,
    room_idx: int,
    needs: tuple[str, ...],
    step: int,
    pool: list[str],
    can_wild: bool,
    steal_bonus: float,
) -> None:
    hand = Counter(g.hands[p])
    end_step = step + 2
    scale = 3.0 if g.version in COIN_VERSIONS else 1.0
    pay_val = 0.65 * BUILD_PAY[g.version][end_step - 1] * scale
    val = pay_val + (7.5 + steal_bonus if end_step == 3 else -0.4)
    for a_idx in range(len(needs)):
        for b_idx in range(a_idx + 1, len(needs)):
            a, b = needs[a_idx], needs[b_idx]
            if hand[a] > 0 and hand[b] > (1 if a == b else 0):
                opts.append((val, room_idx, [(a, False, ""), (b, False, "")]))
            elif hand[a] > 0 and b in pool:
                opts.append((val + 0.8, room_idx, [(a, False, ""), (b, True, "")]))
            elif hand[b] > 0 and a in pool:
                opts.append((val + 0.8, room_idx, [(b, False, ""), (a, True, "")]))
            elif end_step == 3 and can_wild and hand[a] > 0 and len(g.hands[p]) >= 2:
                spare = next((x for x in g.hands[p] if x != a), a)
                opts.append((val - 0.6, room_idx, [(a, False, ""), (spare, False, b)]))


def _bot_turn(g: SixKeysGame, p: int) -> SixKeysGame:
    opts = _build_candidates(g, p)
    scale = 3.0 if g.version in COIN_VERSIONS else 1.0
    w_cash = WORK_CASH[g.version] + (
        GARAGE_BONUS[g.version] if has_key(g, p, "Garage") else 0
    )
    work_val = 0.65 * w_cash * scale + (2.4 if len(g.hands[p]) <= 3 else 0.9)
    if opts and max(opts)[0] >= work_val:
        _, room_idx, plays = max(opts)
        nxt = rush_build(g, p, room_idx, plays)
    else:
        nxt = work(g, p)
    _trim_hand(nxt, p)
    return nxt


def _bot_rent(g: SixKeysGame) -> tuple[list[int], list[int]]:
    bill = g.rent_bill()
    urgent = g.week == g.last_week or g.strikes == STRIKE_LIMIT - 1
    share = (bill + g.players - 1) // g.players
    offers = [min(g.cash[p], share) for p in g.seats()]
    gap = bill - sum(offers)
    for p in seat_order(g.opener, g.players):
        if gap <= 0:
            break
        extra = min(gap, g.cash[p] - offers[p])
        offers[p] += extra
        gap -= extra
    paid: list[int] = []
    for p in g.seats():
        bid = offers[p]
        if g.week == g.last_week and g.version in FINAL_BID_TIEBREAK:
            bid = g.cash[p]
        elif not urgent and g.rng.random() < 0.15 and bid > 0:
            bid = max(0, bid - (1 if g.version in COIN_VERSIONS else 2))
        elif g.cash[p] > bid + 1 and g.rng.random() < 0.25:
            bump = 1 if g.version in COIN_VERSIONS else g.rng.randint(1, 3)
            bid = min(g.cash[p], bid + bump)
        cap = MAX_RENT_BID.get(g.version)
        if cap is not None:
            bid = min(bid, cap)
        paid.append(bid)
    return paid, offers


def simulate(seed: int, version: str = VERSION, players: int = 4) -> SixKeysGame:
    g = setup(seed, version, players=players)
    while not g.result:
        for _ in range(g.turns_per_player()):
            for p in seat_order(g.opener, g.players):
                g = _bot_turn(g, p)
                audit(g)
        paid, offers = _bot_rent(g)
        g = inspect_rent(g, paid, offers)
        audit(g)
    return g
