"""Moving Out 05. Internal resolvers mutate only a staged match."""

from __future__ import annotations

import csv
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from random import Random

VERSION = "moving-out-05.5"
PLANNER = "moving-out-05.5-planner"
FINISH = "moving-out-05.6-tier3"
BUDGET = "moving-out-05.5-budget"
TIER3 = "moving-out-05.6-budget"
FIVE = "moving-out-05.7-five"
FOUR = "moving-out-05.8-four"
CLOSED = "moving-out-05.8-closed"
KEYS = "moving-out-05.9-keys"
LEASE = "moving-out-05.9-lease"
NEIGHBORS = "moving-out-05.9-neighbors"
RESET = "moving-out-05.9-reset"
REHEARSAL = "moving-out-05.9-rehearsal"
INSPECTION = "moving-out-05.9-inspection"
BOND = "moving-out-05.9-bond"
NOTICE = "moving-out-05.9-notice"
SHARED = "moving-out-05.9-shared"
SHARED_THREE = "moving-out-05.9-shared-three"
ENSEMBLE = "moving-out-05.9-ensemble"
CHOICE_FINISH = "moving-out-05.9-choice-finish"
COMBO_TURNS = "moving-out-05.9-combo-turns"
SALE_TUNE = "moving-out-05.9-sale-tune"
FIVE_NOTICE = "moving-out-05.9-five-notice"
OPENERS = "moving-out-05.9-openers"
CHORES = "moving-out-05.9-chores"
EIGHT_WEEKS = "moving-out-05.9-eight-weeks"
LOWER_RENT = "moving-out-05.9-lower-rent"
MIDDLE_PAY = "moving-out-05.9-middle-pay"
HOST = "moving-out-05.9-host"
ENCORE = "moving-out-05.9-encore"
ENCORE_LATE = "moving-out-05.9-encore-late"
ROOM_HOSTS = "moving-out-05.9-room-hosts"
ROOM_HOSTS_EIGHT = "moving-out-05.9-room-hosts-eight"
ROOM_HOSTS_PAY = "moving-out-05.9-room-hosts-pay"
ROOM_HOSTS_CREDIT = "moving-out-05.9-room-hosts-credit"
ROOM_HOSTS_POWERS = "moving-out-05.9-room-hosts-powers"
OPEN_DOOR = "moving-out-05.9-open-door"
OPEN_DOOR_LIGHT = "moving-out-05.9-open-door-light"
OPEN_DOOR_FLAT = "moving-out-05.9-open-door-flat"
OPEN_DOOR_FORTY = "moving-out-05.9-open-door-forty"
OPEN_DOOR_FORTY_FOUR = "moving-out-05.9-open-door-forty-four"
OPEN_DOOR_CHOICE = "moving-out-05.9-open-door-choice"
OPEN_DOOR_CHOICE_FLAT = "moving-out-05.9-open-door-choice-flat"
OPEN_DOOR_CHOICE_PAY = "moving-out-05.9-open-door-choice-pay"
OPEN_DOOR_LISTINGS = "moving-out-05.9-open-door-listings"
OPEN_DOOR_WARNING = "moving-out-05.9-open-door-warning"
OPEN_DOOR_WARNING_PAY = "moving-out-05.9-open-door-warning-pay"
OPEN_DOOR_WARNING_MIDDLE = "moving-out-05.9-open-door-warning-middle"
OPEN_DOOR_HOST = "moving-out-05.9-open-door-host"
OPEN_DOOR_LEAN_DRAW = "moving-out-05.9-open-door-lean-draw"
OPEN_DOOR_FLEX_SETUP = "moving-out-05.9-open-door-flex-setup"
OPEN_DOOR_SETUP_ONLY = "moving-out-05.9-open-door-setup-only"
OPEN_DOOR_PREP = "moving-out-05.9-open-door-prep"
OPEN_DOOR_ANY_ORDER = "moving-out-05.9-open-door-any-order"
OPEN_DOOR_TWO_ITEMS = "moving-out-05.9-open-door-two-items"
OPEN_DOOR_ONE_MOVE = "moving-out-05.9-open-door-one-move"
OPEN_DOOR_ONE_MOVE_32 = "moving-out-05.9-open-door-one-move-32"
OPEN_DOOR_PARTNER_ACT = "moving-out-05.9-open-door-partner-act"
OPEN_DOOR_PARTNER_ACT_6 = "moving-out-05.9-open-door-partner-act-6"
OPEN_DOOR_ROOM_PERKS = "moving-out-05.9-open-door-room-perks"
OPEN_DOOR_SPONSORED_ITEM = "moving-out-05.9-open-door-sponsored-item"
CLEAN_HOUSE = "moving-out-05.10-clean-house"
OPEN_DOOR_DEPOSIT = "moving-out-05.9-open-door-deposit"
PARTNER_ACT_VARIANTS = (OPEN_DOOR_PARTNER_ACT, OPEN_DOOR_PARTNER_ACT_6)
ONE_MOVE_VARIANTS = (
    OPEN_DOOR_ONE_MOVE,
    OPEN_DOOR_ONE_MOVE_32,
    OPEN_DOOR_ROOM_PERKS,
    OPEN_DOOR_SPONSORED_ITEM,
    CLEAN_HOUSE,
    *PARTNER_ACT_VARIANTS,
)
FINAL_RENT_REQUIRED = (CLEAN_HOUSE,)
WEEKLY_EXHAUST_VARIANTS = (CLEAN_HOUSE,)
ABILITY_CAP = {CLEAN_HOUSE: 3}
CLEAN_DRAW_VARIANTS = (CLEAN_HOUSE,)
TWO_ITEM_VARIANTS = (OPEN_DOOR_TWO_ITEMS, *ONE_MOVE_VARIANTS)
UNORDERED_ACTIVITY_VARIANTS = (OPEN_DOOR_ANY_ORDER, *TWO_ITEM_VARIANTS)
CHOICE_SETUP_VARIANTS = (OPEN_DOOR_FLEX_SETUP, OPEN_DOOR_SETUP_ONLY, OPEN_DOOR_PREP)
FLAT_OPENER_VARIANTS = (
    OPEN_DOOR_FLAT,
    OPEN_DOOR_FORTY,
    OPEN_DOOR_FORTY_FOUR,
    OPEN_DOOR_CHOICE,
    OPEN_DOOR_CHOICE_FLAT,
    OPEN_DOOR_CHOICE_PAY,
    OPEN_DOOR_LISTINGS,
    OPEN_DOOR_WARNING,
    OPEN_DOOR_WARNING_PAY,
    OPEN_DOOR_WARNING_MIDDLE,
    OPEN_DOOR_HOST,
    OPEN_DOOR_LEAN_DRAW,
    *UNORDERED_ACTIVITY_VARIANTS,
    OPEN_DOOR_DEPOSIT,
    *CHOICE_SETUP_VARIANTS,
)
FREE_OPENER_VARIANTS = (
    OPEN_DOOR,
    OPEN_DOOR_LIGHT,
    *(variant for variant in FLAT_OPENER_VARIANTS if variant not in ONE_MOVE_VARIANTS),
)
CHOICE_FINISH_VARIANTS = (
    CHOICE_FINISH,
    OPEN_DOOR_CHOICE,
    OPEN_DOOR_CHOICE_FLAT,
    OPEN_DOOR_CHOICE_PAY,
    OPEN_DOOR_WARNING,
    OPEN_DOOR_WARNING_PAY,
    OPEN_DOOR_WARNING_MIDDLE,
    OPEN_DOOR_HOST,
    OPEN_DOOR_LEAN_DRAW,
    OPEN_DOOR_FLEX_SETUP,
    OPEN_DOOR_PREP,
    OPEN_DOOR_DEPOSIT,
)
ROOM_TITLE_VARIANTS = (
    ROOM_HOSTS,
    ROOM_HOSTS_EIGHT,
    ROOM_HOSTS_PAY,
    ROOM_HOSTS_CREDIT,
    ROOM_HOSTS_POWERS,
    *FREE_OPENER_VARIANTS,
    *ONE_MOVE_VARIANTS,
)
TITLE_STACK = (ENCORE_LATE, *ROOM_TITLE_VARIANTS)
TITLE_VARIANTS = (ENCORE, *TITLE_STACK)
LAST_CLAIM = "moving-out-05.9-last-claim"
LAST_CLAIM_PAY = "moving-out-05.9-last-claim-pay"
LIGHT_MESS = "moving-out-05.9-light-mess"
RENT_POT = "moving-out-05.9-rent-pot"
RENT_CREDIT_VARIANTS = (RENT_POT, ROOM_HOSTS_CREDIT, ROOM_HOSTS_POWERS)
RECENT_TIES = (LAST_CLAIM, LAST_CLAIM_PAY, LIGHT_MESS, RENT_POT, *TITLE_STACK)
OPENING_ONLY = (
    OPENERS,
    CHORES,
    EIGHT_WEEKS,
    LOWER_RENT,
    MIDDLE_PAY,
    HOST,
    ENCORE,
    *RECENT_TIES,
)
FIXED_WEEKS = {
    EIGHT_WEEKS: 8,
    ROOM_HOSTS_EIGHT: 8,
    ROOM_HOSTS_PAY: 8,
    ROOM_HOSTS_CREDIT: 8,
    ROOM_HOSTS_POWERS: 8,
    **dict.fromkeys(ONE_MOVE_VARIANTS, 8),
    **dict.fromkeys(FREE_OPENER_VARIANTS, 8),
}
FOLLOW_UP_VARIANTS = (
    COMBO_TURNS,
    SALE_TUNE,
    FIVE_NOTICE,
    *(variant for variant in OPENING_ONLY if variant not in ONE_MOVE_VARIANTS),
)
CARD_REVISIONS = (ENSEMBLE, CHOICE_FINISH, *FOLLOW_UP_VARIANTS, *ONE_MOVE_VARIANTS)
GARAGE_SALE_PAY = {SALE_TUNE: 10}
CLEAN_SHIFT_PAY = {CHORES: 4}
BASE_RENT = {
    LOWER_RENT: 32,
    OPEN_DOOR_ONE_MOVE_32: 32,
    OPEN_DOOR_PARTNER_ACT: 32,
    OPEN_DOOR_PARTNER_ACT_6: 32,
    OPEN_DOOR_ROOM_PERKS: 32,
    OPEN_DOOR_SPONSORED_ITEM: 32,
    CLEAN_HOUSE: 32,
    OPEN_DOOR_FORTY: 40,
    OPEN_DOOR_FORTY_FOUR: 44,
    OPEN_DOOR_CHOICE: 40,
    OPEN_DOOR_CHOICE_PAY: 40,
    OPEN_DOOR_LISTINGS: 40,
    OPEN_DOOR_WARNING_PAY: 40,
}
MESS_CHARGE = {
    LIGHT_MESS: 4,
    OPEN_DOOR_LIGHT: 4,
    **dict.fromkeys(FLAT_OPENER_VARIANTS, 0),
}
STRIKE_LIMIT = {
    OPEN_DOOR_WARNING: 2,
    OPEN_DOOR_WARNING_PAY: 2,
    OPEN_DOOR_WARNING_MIDDLE: 2,
    OPEN_DOOR_HOST: 2,
}
HOST_VARIANTS = (HOST, OPEN_DOOR_HOST)
SETUP_PAY = {
    SHARED: 4,
    SHARED_THREE: 3,
    **dict.fromkeys(CARD_REVISIONS, 4),
    MIDDLE_PAY: 6,
    LAST_CLAIM_PAY: 6,
    ROOM_HOSTS_PAY: 6,
    ROOM_HOSTS_CREDIT: 6,
    ROOM_HOSTS_POWERS: 6,
    **dict.fromkeys(FREE_OPENER_VARIANTS, 6),
    OPEN_DOOR_CHOICE_PAY: 8,
    OPEN_DOOR_WARNING_PAY: 8,
    OPEN_DOOR_WARNING_MIDDLE: 8,
    OPEN_DOOR_HOST: 8,
    **dict.fromkeys(ONE_MOVE_VARIANTS, 6),
}
NOTICE_VARIANTS = (NOTICE, *SETUP_PAY)
CONTRIBUTION_TIES = (BOND, *(v for v in NOTICE_VARIANTS if v not in RECENT_TIES))
INSPECTION_RESETS = (INSPECTION, BOND, *NOTICE_VARIANTS)
DEADLINE = (KEYS, LEASE, NEIGHBORS, RESET, REHEARSAL, *INSPECTION_RESETS)
PUBLIC_CASH = (FOUR, *DEADLINE)
CLAIMS = {FIVE: 5, CLOSED: 4, FOUR: 4, **dict.fromkeys(DEADLINE, 4)}
CLAIMS[FIVE_NOTICE] = 5
VARIANTS = (VERSION, PLANNER, FINISH, BUDGET, TIER3, *CLAIMS)
ROOT = Path(__file__).resolve().parents[2] / "outputs/playtests/moving_out"
ROOMS = ("Lounge", "Kitchen", "Garden", "Garage", "Laundry", "Bathroom")
ROOM_IP = ((0, 0), (0, 0), (0, 1), (0, 0), (0, 0), (0, 0))
ROOM_CASH = ((0, 0), (0, 0), (0, 0), (3, 5), (0, 0), (0, 0))
EXTRA_DRAW = (2, 0, 0, 0, 1, 0)
ROOM_ORDER = (2, 0, 1, 3, 4, 5)
SEATS = range(4)
SLOTS = ("First", "Second", "Third")
with (ROOT / "deck.csv").open() as f:
    CARDS = {
        str(int(row["Recipe"][1:])) + row["Kind"][0]: row for row in csv.DictReader(f)
    }
with (ROOT / "final-items.csv").open() as f:
    FINAL_ALTERNATIVE = {row["recipe"]: row["alternative"] for row in csv.DictReader(f)}
with (ROOT / "setup-items.csv").open() as f:
    SETUP_ALTERNATIVE = {row["recipe"]: row["alternative"] for row in csv.DictReader(f)}
ACTIVITY_NAMES = {row["Recipe"]: row["Activity"] for row in CARDS.values()}
ITEMS = sorted({v[s] for v in CARDS.values() for s in SLOTS})
NAMES = ("Mina", "Jules", "Frankie", "Kit")


@dataclass(frozen=True)
class Style:
    cash: float
    draw: float
    ability: float
    clean: float
    rent: float
    bluff: float
    markup: int
    trust: float
    borrow: int
    risk: float


STYLES = (
    Style(0.29, 0.43, 2.25, 1.95, 1.08, 0.08, 1, 0.85, 3, 0.05),
    Style(0.24, 0.61, 2.35, 1.35, 1, 0.16, 2, 0.72, 2, 0.18),
    Style(0.30, 0.40, 2.70, 0.80, 0.84, 0.50, 2, 0.20, 3, 0.78),
    Style(0.26, 0.51, 3.25, 1.75, 0.98, 0.26, 2, 0.55, 3, 0.24),
)


@dataclass
class Room:
    card: str
    placed: list[str] = field(default_factory=list)
    dirty: bool = False
    credited: list[str] = field(default_factory=list)

    def need(self) -> str:
        return "" if self.dirty else CARDS[self.card][SLOTS[len(self.placed)]]


@dataclass
class Game:
    rng: Random
    deck: list[str]
    stack: list[str]
    rooms: list[Room]
    hands: list[list[str]]
    owns: list[list[str]]
    opener: int
    cash: list[int] = field(default_factory=lambda: [8] * 4)
    ip: list[int] = field(default_factory=lambda: [0] * 4)
    seen: set[str] = field(default_factory=set)
    waste: list[str] = field(default_factory=list)
    week: int = 1
    strikes: int = 0
    short: list[int] = field(default_factory=lambda: [0] * 4)
    logs: list[dict] = field(default_factory=list)
    result: str = ""
    last_week: int = 10
    income: int = 0
    variant: str = VERSION
    private: list[set[tuple[int, str]]] = field(
        default_factory=lambda: [set() for _ in SEATS]
    )
    notes: list[list[str]] = field(default_factory=lambda: [[] for _ in SEATS])
    titles: dict[str, int] = field(default_factory=dict)
    rent_credit: int = 0
    room_perks: dict[str, str] = field(default_factory=dict)
    retired: list[str] = field(default_factory=list)
    exhausted: set[str] = field(default_factory=set)

    def record(self, p: int, event: str, **facts: object) -> None:
        self.logs.append(dict(week=self.week, seat=p, event=event, **facts))

    def clone(self) -> "Game":
        return deepcopy(self, {id(self.logs): self.logs.copy()})

    def dirty(self) -> list[int]:
        return [r for r, b in enumerate(self.rooms) if b.dirty]

    def cleanable(self) -> list[int]:
        return [r for r in self.dirty() if self.rooms[r].card or self.stack]

    def open_rooms(self) -> list[int]:
        return [r for r, b in enumerate(self.rooms) if not b.placed and not b.dirty]

    def earn(self, p: int, v: int) -> None:
        check(self.cash[p] + v >= 0)
        self.cash[p] += v
        self.income += v

    def raw(self, n: int) -> list[str]:
        result = []
        for _ in range(n):
            if not self.deck:
                self.deck, self.waste = self.waste, []
                self.rng.shuffle(self.deck)
            if self.deck:
                result.append(self.deck.pop())
        return result

    def draw(self, p: int, n: int = 1) -> None:
        got = self.raw(n)
        self.hands[p].extend(got)
        self.record(p, "draw", items=got)

    def discard(self, p: int, s: str) -> None:
        check(s in self.hands[p])
        self.hands[p].remove(s)
        self.waste.append(s)
        self.record(p, "discard", item=s)

    def steal(self, p: int, q: int, n: int) -> None:
        check(q in SEATS and q != p)
        take = min(n, self.ip[q])
        self.ip[p] += take
        self.ip[q] -= take
        self.record(p, "steal", victim=q, amount=take)


def check(b: bool) -> None:
    if not b:
        raise ValueError("Illegal Moving Out play")


def setup(seed: int, variant: str = VERSION) -> Game:
    check(variant in VARIANTS)
    rng = Random(seed)
    deck = ITEMS * 6
    stack = list(CARDS)
    rng.shuffle(deck)
    rng.shuffle(stack)
    g = Game(
        rng,
        deck,
        stack,
        [Room(stack.pop()) for _ in SEATS],
        [[deck.pop() for _ in range(5)] for _ in SEATS],
        [[stack.pop()] for _ in SEATS],
        seed % 4,
    )
    # Preserve the four original rooms and all starting abilities for paired trials.
    g.rooms.extend(Room(stack.pop()) for _ in ROOMS[len(g.rooms) :])
    g.variant = variant
    g.last_week = FIXED_WEEKS.get(variant, g.last_week)
    g.record(-1, "setup", seed=seed, version=variant, opener=g.opener, **snapshot(g))
    return g


def snapshot(g: Game) -> dict:
    state = dict(
        cash=g.cash.copy(),
        ip=g.ip.copy(),
        hands=[h.copy() for h in g.hands],
        owns=[h.copy() for h in g.owns],
        seen=sorted(g.seen),
        board=[(b.card, len(b.placed), b.dirty) for b in g.rooms],
        strikes=g.strikes,
    )
    if g.variant in TITLE_VARIANTS:
        state["titles"] = g.titles.copy()
    if g.variant == OPEN_DOOR_ROOM_PERKS:
        state["room_perks"] = g.room_perks.copy()
    if g.variant in RENT_CREDIT_VARIANTS:
        state["rent_credit"] = g.rent_credit
    if g.variant in WEEKLY_EXHAUST_VARIANTS:
        state["exhausted"] = sorted(g.exhausted)
    return state


@dataclass(frozen=True)
class View:
    p: int
    hand: tuple[str, ...]
    owns: tuple[str, ...]
    funds: int
    points: tuple[int, ...]
    needs: tuple[str, ...]
    slots: tuple[int, ...]
    revealed: tuple[tuple[int, str], ...]
    dirty: tuple[int, ...]
    short: tuple[int, ...]
    week: int
    strikes: int
    top: str
    discard: tuple[str, ...]
    private: tuple[tuple[int, str], ...]
    recipes: tuple[tuple[str, ...], ...]
    finish_ip: bool
    budget: bool
    goal: int
    balances: tuple[int, ...] = ()
    escape_cash: int = 20
    final_ranking: bool = False
    room_incentives: bool = False
    clean_recovers: bool = False
    revised_cards: bool = False
    ensemble_cards: bool = False
    rent_tiebreak: bool = False
    final_notice: bool = False
    setup_pay: int = 0
    last_week: int = 10
    follow_up: bool = False
    garage_sale_pay: int = 12
    opening_only: bool = False
    clean_shift_pay: int = 0
    base_share: int = 9
    hosting: bool = False
    room_title_holders: tuple[int, ...] = ()
    recent_tiebreak: bool = False
    mess_share: int = 2
    partner_gift: bool = False
    rent_credit: int = 0
    social_powers: bool = False
    strike_limit: int = 3
    finish_items: tuple[tuple[str, ...], ...] = ()
    double_setup: bool = False
    any_order: bool = False
    two_items: bool = False
    activity_deck: bool = True
    cleanable: tuple[int, ...] = ()
    partner_act: bool = False
    build_payment: int = 4
    sponsored_item: bool = False
    exhausted: tuple[str, ...] = ()
    clean_house: bool = False


def build_payment(variant: str) -> int:
    return 6 if variant == OPEN_DOOR_PARTNER_ACT_6 else 4


def placement_stage(g: Game, room: Room) -> int:
    """Skip the middle reward in two-item variants, keeping finish abilities legal."""
    placed = len(room.placed)
    return 2 if placed == 1 and g.variant in TWO_ITEM_VARIANTS else placed


def remaining_items(room: Room) -> tuple[str, ...]:
    if room.dirty:
        return ()
    needs = [CARDS[room.card][slot] for slot in SLOTS]
    for item in room.credited:
        needs.remove(item)
    return tuple(needs)


def alternate(g: Game, room: Room, slot: int) -> str:
    if room.dirty:
        return ""
    recipe = CARDS[room.card]["Recipe"]
    if slot == 1 and g.variant in CHOICE_SETUP_VARIANTS:
        return SETUP_ALTERNATIVE[recipe]
    if slot == 2 and g.variant in CHOICE_FINISH_VARIANTS:
        return FINAL_ALTERNATIVE[recipe]
    return ""


def matching(g: Game, r: int) -> tuple[str, ...]:
    room = g.rooms[r]
    if g.variant in UNORDERED_ACTIVITY_VARIANTS:
        return remaining_items(room)
    need = room.need()
    if not need:
        return ()
    other = alternate(g, room, len(room.placed))
    return (need, other) if other else (need,)


def needed_item(g: Game, p: int, r: int) -> str:
    choices = matching(g, r)
    return next(
        (item for item in choices if item in g.hands[p]), choices[0] if choices else ""
    )


def recipe_for(g: Game, p: int, room: Room) -> tuple[str, ...]:
    if room.dirty and g.variant != OPEN_DOOR_LISTINGS:
        return ()
    if g.variant in UNORDERED_ACTIVITY_VARIANTS:
        available = sorted(
            remaining_items(room), key=lambda item: item not in g.hands[p]
        )
        return (*room.placed, *available)
    recipe = [CARDS[room.card][s] for s in SLOTS]
    for slot, primary in enumerate(recipe):
        other = alternate(g, room, slot)
        if other and primary not in g.hands[p] and other in g.hands[p]:
            recipe[slot] = other
    return tuple(recipe)


def title_key(g: Game, r: int) -> str:
    if g.variant in ROOM_TITLE_VARIANTS:
        return ROOMS[r]
    card = g.rooms[r].card
    return CARDS[card]["Recipe"] if card else ""


def _view_flags(g: Game, p: int) -> dict[str, object]:
    return dict(
        finish_items=placement_choices(g),
        double_setup=g.variant == OPEN_DOOR_PREP,
        any_order=g.variant in UNORDERED_ACTIVITY_VARIANTS,
        two_items=g.variant in TWO_ITEM_VARIANTS,
        activity_deck=bool(g.stack),
        cleanable=tuple(g.cleanable()),
        partner_act=g.variant in PARTNER_ACT_VARIANTS,
        build_payment=build_payment(g.variant),
        sponsored_item=g.variant in (OPEN_DOOR_SPONSORED_ITEM, CLEAN_HOUSE),
        exhausted=tuple(sorted(g.exhausted)),
        clean_house=g.variant == CLEAN_HOUSE,
    )


def view(g: Game, p: int) -> View:
    return View(
        p,
        tuple(g.hands[p]),
        tuple(g.owns[p]),
        g.cash[p],
        tuple(g.ip),
        tuple(needed_item(g, p, r) for r in range(len(g.rooms))),
        tuple(placement_stage(g, b) for b in g.rooms),
        tuple((q, k) for q in SEATS for k in g.owns[q] if k in g.seen),
        tuple(g.dirty()),
        tuple(g.short),
        g.week,
        g.strikes,
        g.waste[-1] if g.waste else "",
        tuple(g.waste),
        tuple(sorted(g.private[p])),
        tuple(recipe_for(g, p, b) for b in g.rooms),
        g.variant in (FINISH, TIER3, *CLAIMS),
        g.variant in (BUDGET, TIER3, *CLAIMS),
        CLAIMS.get(g.variant, 15),
        tuple(g.cash) if g.variant in PUBLIC_CASH else (),
        cash_goal(g.variant),
        g.variant in DEADLINE,
        g.variant == NEIGHBORS,
        g.variant == RESET,
        g.variant == REHEARSAL,
        g.variant in CARD_REVISIONS,
        g.variant in CONTRIBUTION_TIES,
        g.variant in NOTICE_VARIANTS,
        SETUP_PAY.get(g.variant, 0),
        g.last_week,
        g.variant in FOLLOW_UP_VARIANTS,
        GARAGE_SALE_PAY.get(g.variant, 12),
        g.variant in OPENING_ONLY,
        CLEAN_SHIFT_PAY.get(g.variant, 0),
        BASE_RENT.get(g.variant, 36) // len(SEATS),
        g.variant in HOST_VARIANTS,
        tuple(g.titles.get(title_key(g, r), -1) for r in range(len(g.rooms)))
        if g.variant in TITLE_VARIANTS
        else (),
        g.variant in RECENT_TIES,
        MESS_CHARGE.get(g.variant, 8) // len(SEATS),
        g.variant in TITLE_STACK,
        g.rent_credit,
        g.variant == ROOM_HOSTS_POWERS,
        STRIKE_LIMIT.get(g.variant, 3),
        **_view_flags(g, p),  # type: ignore[arg-type]
    )


def placement_choices(g: Game) -> tuple[tuple[str, ...], ...]:
    variants = (
        *CHOICE_FINISH_VARIANTS,
        *CHOICE_SETUP_VARIANTS,
        *UNORDERED_ACTIVITY_VARIANTS,
    )
    if g.variant == CHOICE_FINISH or g.variant not in variants:
        return ()
    return tuple(matching(g, r) for r in range(len(g.rooms)))


def order(start: int) -> list[int]:
    return [(start + i) % 4 for i in SEATS]


def pay(g: Game, p: int, q: int, cost: int) -> None:
    check(
        p in SEATS
        and q in SEATS
        and p != q
        and type(cost) is int
        and 0 <= cost <= g.cash[p]
    )
    g.cash[p] -= cost
    g.cash[q] += cost


def sell(g: Game, p: int, q: int, item: str, cost: int) -> None:
    check(q in SEATS and item in g.hands[q])
    pay(g, p, q, cost)
    g.hands[q].remove(item)
    g.hands[p].append(item)
    g.record(p, "sale", seller=q, item=item, cost=cost)


def clean(g: Game, p: int, r: int) -> None:
    check(r in g.cleanable())
    room = g.rooms[r]
    if not room.card:
        room.card = g.stack.pop()
    room.dirty = False
    g.record(p, "clean", room=ROOMS[r], recipe=CARDS[room.card]["Recipe"])


def clean_shift(g: Game, p: int, r: int) -> None:
    wage = CLEAN_SHIFT_PAY.get(g.variant, 0)
    clean(g, p, r)
    if wage:
        g.earn(p, wage)
        g.record(p, "chore_pay", amount=wage)
    if g.variant in CLEAN_DRAW_VARIANTS:
        g.draw(p)


def place(
    g: Game,
    p: int,
    r: int,
    item: str,
    sub: bool = False,
    victim: int | None = None,
    *,
    forego_cash: bool = False,
    redraw: tuple[str, ...] | None = None,
    as_item: str = "",
    recovery: str = "",
) -> None:
    check(p in SEATS and r in range(len(g.rooms)) and item in g.hands[p])
    check(victim is None or (victim in SEATS and victim != p and r == 1))
    room = g.rooms[r]
    check(not room.dirty and (sub or item in matching(g, r)))
    slot = placement_stage(g, room)
    check(not recovery or (r == 2 and slot == 0 and recovery in g.waste))
    check(not forego_cash or (g.variant in HOST_VARIANTS and slot == 1))
    if redraw is not None:
        remaining = Counter(g.hands[p]) - Counter([item])
        check(
            r == 5
            and slot == 0
            and len(redraw) <= 2
            and not Counter(redraw) - remaining
        )
    if g.variant in UNORDERED_ACTIVITY_VARIANTS:
        needs = remaining_items(room)
        credited = as_item or (item if item in needs else needs[0])
        check(credited in needs and (sub or credited == item))
        room.credited.append(credited)
    else:
        check(not as_item)
    name = CARDS[room.card]["Activity"]
    g.hands[p].remove(item)
    room.placed.append(item)
    g.record(p, "place", item=item, room=ROOMS[r], slot=slot + 1, activity=name)
    if g.variant in UNORDERED_ACTIVITY_VARIANTS and credited != item:
        g.logs[-1]["as_item"] = credited
    if slot == 2:
        if g.variant in TWO_ITEM_VARIANTS:
            g.earn(p, SETUP_PAY[g.variant])
        finish_activity(g, p, r, name)
    elif not forego_cash:
        reward(g, p, r, slot, victim, redraw=redraw, recovery=recovery)
    if slot or g.variant != OPEN_DOOR_LEAN_DRAW:
        g.draw(p)


def finish_activity(g: Game, p: int, r: int, name: str) -> None:
    room = g.rooms[r]
    if g.variant in TITLE_VARIANTS:
        key = title_key(g, r)
        previous = g.titles.get(key)
        if previous is not None:
            g.ip[previous] -= 1
        if g.variant == OPEN_DOOR_ROOM_PERKS:
            award_room_perk(g, key, room.card, previous)
        g.titles[key] = p
        g.ip[p] += 1
        location = (
            {"room": key} if g.variant in ROOM_TITLE_VARIANTS else {"recipe": key}
        )
        g.record(p, "title", previous=previous, **location)
    elif g.variant in CLAIMS:
        g.ip[p] = len(g.owns[p])
    elif g.variant in (FINISH, TIER3):
        g.ip[p] += 1
        g.record(p, "completion_ip", room=ROOMS[r])
    g.owns[p].append(room.card)
    g.waste.extend(room.placed)
    next_activity = g.stack.pop() if g.variant == OPEN_DOOR_LISTINGS and g.stack else ""
    g.rooms[r] = Room(next_activity, dirty=True)
    g.record(p, "finish", card=room.card, activity=name)


def retire_ability(g: Game, p: int, card: str) -> None:
    check(p in SEATS and card in g.owns[p])
    g.owns[p].remove(card)
    g.seen.discard(card)
    g.exhausted.discard(card)
    for known in g.private:
        known.discard((p, card))
    g.retired.append(card)
    g.record(p, "ability_retired", card=card)


def award_room_perk(g: Game, room: str, card: str, previous: int | None) -> None:
    old = g.room_perks.get(room)
    if old:
        assert previous is not None
        g.owns[previous].remove(old)
        g.seen.discard(old)
        for known in g.private:
            known.discard((previous, old))
        g.retired.append(old)
        g.record(previous, "perk_retired", room=room, card=old)
    g.room_perks[room] = card


def followup_allowed(g: Game, seat: int, start: int) -> bool:
    return not any(
        event["event"] == "place"
        and event["seat"] == seat
        and (g.variant not in FREE_OPENER_VARIANTS or event["slot"] == 1)
        for event in g.logs[start:]
    )


def can_host(v: View, r: int) -> bool:
    if not (v.hosting and 0 <= r < len(v.recipes) and v.slots[r] == 1):
        return False
    needs = Counter(v.recipes[r][1:])
    return bool(needs) and all(v.hand.count(item) >= n for item, n in needs.items())


def host_activity(g: Game, p: int, r: int) -> None:
    check(p in SEATS)
    visible = view(g, p)
    check(can_host(visible, r))
    second, third = visible.recipes[r][1:]
    place(g, p, r, second, forego_cash=True)
    place(g, p, r, third)
    g.record(p, "host", room=ROOMS[r], foregone=SETUP_PAY[g.variant])


def can_prepare(v: View, r: int) -> bool:
    if not (v.double_setup and 0 <= r < len(v.recipes) and not v.slots[r]):
        return False
    requirements = Counter(v.recipes[r][:2])
    return bool(requirements) and not (requirements - Counter(v.hand))


def prepare_activity(g: Game, p: int, r: int, victim: int | None = None) -> None:
    check(p in SEATS)
    visible = view(g, p)
    check(can_prepare(visible, r))
    opening, setup_item = visible.recipes[r][:2]
    place(g, p, r, opening, victim=victim)
    place(g, p, r, setup_item)
    g.record(p, "prepare", room=ROOMS[r])


def replace_plan(g: Game, r: int) -> None:
    check(r in g.open_rooms() and bool(g.stack))
    g.stack.insert(0, g.rooms[r].card)
    g.rooms[r].card = g.stack.pop()


def inspect_ability(g: Game, p: int, q: int, card: str) -> None:
    check(p in SEATS and q in SEATS and p != q and card in g.owns[q])
    g.private[p].add((q, card))
    g.record(p, "private_show", target=q, card=card, public=card in g.seen)


def raid(g: Game, p: int, q: int, slot: int) -> None:
    check(p in SEATS and q in SEATS and p != q and slot in (0, 1))
    if slot:
        amount = min(3, g.cash[q])
        pay(g, q, p, amount)
        g.record(p, "cash_theft", victim=q, amount=amount)
    else:
        item = g.rng.choice(g.hands[q]) if g.hands[q] else ""
        if item:
            g.hands[q].remove(item)
            g.hands[p].append(item)
        g.record(p, "item_theft", victim=q, item=item)


def salvage(g: Game, p: int) -> None:
    if g.waste:
        item = g.waste.pop()
        g.hands[p].append(item)
        g.record(p, "salvage", item=item)


def recover(g: Game, p: int, preferred: str = "") -> None:
    if g.waste:
        needs = all_needs(g)
        item = preferred or max(
            reversed(g.waste), key=lambda x: (x in needs, x not in g.hands[p])
        )
        g.waste.remove(item)
        g.hands[p].append(item)
        g.record(p, "recover", item=item)


def all_needs(g: Game) -> set[str]:
    if g.variant in UNORDERED_ACTIVITY_VARIANTS:
        return {item for room in g.rooms for item in remaining_items(room)}
    return {room.need() for room in g.rooms}


def reward(
    g: Game,
    p: int,
    r: int,
    slot: int,
    victim: int | None = None,
    *,
    redraw: tuple[str, ...] | None = None,
    recovery: str = "",
) -> None:
    if g.variant in SETUP_PAY and slot == 1:
        g.earn(p, SETUP_PAY[g.variant])
        return
    if g.variant == NEIGHBORS and r == 0 and slot == 1:
        g.draw(p, 1)
        return
    if g.variant == NEIGHBORS and r == 2 and slot == 1:
        recover(g, p)
        return
    if g.variant in (FINISH, TIER3, *CLAIMS) and r in (0, 2) and slot == 1:
        return
    g.ip[p] += ROOM_IP[r][slot]
    income = (
        4
        if g.variant == CLEAN_HOUSE and r == 3 and not slot
        else 2
        if g.variant == CLEAN_HOUSE and r == 4 and not slot
        else 3
        if g.variant == NEIGHBORS and r == 3 and slot == 1
        else ROOM_CASH[r][slot]
    )
    g.earn(p, income)
    if not slot and EXTRA_DRAW[r]:
        g.draw(p, EXTRA_DRAW[r])
    q = max(order(p + 1)[:3], key=g.ip.__getitem__)
    if r == 0 and slot:
        g.steal(p, q, 1)
    elif r == 1:
        raid(g, p, q if victim is None else victim, slot)
    elif r == 2 and not slot and g.waste:
        recover(g, p, recovery)
    elif r == 4 and slot and g.stack and g.open_rooms():
        target = max(g.open_rooms(), key=lambda i: g.rooms[i].need() not in g.hands[p])
        old = g.rooms[target].card
        replace_plan(g, target)
        g.record(p, "laundry", room=ROOMS[target], old=old, new=g.rooms[target].card)
    elif r == 5 and not slot:
        bathroom_redraw(g, p, redraw)
    elif r == 5 and slot:
        # The rival may show a known ability to protect an unrevealed one.
        card = max(g.owns[q], key=lambda k: k in g.seen)
        inspect_ability(g, p, q, card)


def bathroom_redraw(g: Game, p: int, items: tuple[str, ...] | None) -> None:
    if items is None:
        needs = (
            {item for r in range(len(g.rooms)) for item in matching(g, r)}
            if g.variant in CHOICE_SETUP_VARIANTS
            else all_needs(g)
        )
        items = tuple([x for x in g.hands[p] if x not in needs][:2])
    for item in items:
        g.discard(p, item)
    g.draw(p, len(items))
    g.record(p, "exchange", count=len(items))


def gross_bill(g: Game) -> int:
    return BASE_RENT.get(g.variant, 36) + MESS_CHARGE.get(g.variant, 8) * len(g.dirty())


def bill(g: Game) -> int:
    return max(0, gross_bill(g) - g.rent_credit)


def cash_goal(variant: str) -> int:
    return (
        0
        if variant in DEADLINE and variant != LEASE
        else 10
        if variant == LEASE
        else 20
    )


def reset_mess(g: Game) -> None:
    """Inspection clears mess after it has been charged to the house."""
    for r in g.cleanable():
        if not g.rooms[r].card and not g.stack:
            continue
        room = g.rooms[r]
        if not room.card:
            room.card = g.stack.pop()
        room.dirty = False
        g.record(-1, "inspection_clean", room=ROOMS[r])


def advance_inspection(g: Game, goal: int) -> None:
    if (
        g.variant in NOTICE_VARIANTS
        and g.variant not in FIXED_WEEKS
        and max(g.ip) >= goal
        and g.week + 1 < g.last_week
    ):
        g.last_week = g.week + 1
        g.record(-1, "notice", final_week=g.last_week)
    if g.variant in INSPECTION_RESETS:
        reset_mess(g)
    if g.variant in WEEKLY_EXHAUST_VARIANTS:
        g.exhausted.clear()


def final_ties(g: Game, paid: list[int]) -> list[int]:
    if g.variant == OPEN_DOOR_DEPOSIT:
        recent = title_stack(g.logs)
        ranked = sorted(SEATS, key=lambda p: (g.cash[p], recent[p]))
        return [ranked.index(p) for p in SEATS]
    if g.variant in TITLE_STACK:
        return title_stack(g.logs)
    if g.variant in RECENT_TIES:
        last = [-1] * len(SEATS)
        for i, event in enumerate(g.logs):
            if event["event"] == "finish":
                last[event["seat"]] = i
        return last
    return paid if g.variant in CONTRIBUTION_TIES else g.cash


def title_stack(logs: list[dict]) -> list[int]:
    last = [0] * len(SEATS)
    for i, e in enumerate(logs, start=1):
        if e["event"] != "title" or e["seat"] == e["previous"]:
            continue
        last[e["seat"]] = i
        if e["previous"] is not None:
            last[e["previous"]] = -i
    return last


def room_score_track(g: Game) -> tuple[tuple[int, ...], ...]:
    priority = (
        title_stack(g.logs)
        if g.variant == OPEN_DOOR_DEPOSIT
        else final_ties(g, [0] * len(SEATS))
    )
    top_first = sorted(SEATS, key=lambda seat: priority[seat], reverse=True)
    return tuple(
        tuple(seat for seat in top_first if g.ip[seat] == score)
        for score in range(len(ROOMS) + 1)
    )


def inspect_rent(g: Game, paid: list[int], pledged: list[int]) -> Game:
    check(not g.result and len(paid) == len(pledged) == 4)
    check(all(type(x) is int and 0 <= x <= g.cash[i] for i, x in enumerate(paid)))
    t = g.clone()
    ok = sum(paid) >= bill(t)
    if t.variant in RENT_CREDIT_VARIANTS:
        t.rent_credit = max(0, g.rent_credit + sum(paid) - gross_bill(g))
    t.strikes += int(not ok)
    for p in SEATS:
        t.cash[p] -= paid[p]
        t.short[p] += int(pledged[p] > paid[p])
    priority = order(t.opener + 1)
    goal = CLAIMS.get(t.variant, 15)
    if t.variant in CLAIMS and t.variant not in TITLE_VARIANTS:
        t.ip = [len(h) - 1 for h in t.owns]
    qualified = [
        p
        for p in priority
        if t.variant not in NOTICE_VARIANTS
        and t.ip[p] >= goal
        and t.cash[p] >= cash_goal(t.variant)
    ]
    tiebreak = final_ties(t, paid)
    if ok and qualified:
        t.result = NAMES[max(qualified, key=lambda p: (t.ip[p], tiebreak[p]))]
    elif t.strikes == STRIKE_LIMIT.get(t.variant, 3) or (
        t.variant in FINAL_RENT_REQUIRED and t.week == t.last_week and not ok
    ):
        t.result = "Eviction"
    elif t.week == t.last_week:
        if t.variant in DEADLINE and max(t.ip) > 0:
            t.result = NAMES[max(priority, key=lambda p: (t.ip[p], tiebreak[p]))]
        else:
            t.result = "Timeout"
    t.record(
        -1,
        "rent",
        bill=bill(g),
        paid=paid.copy(),
        pledges=pledged.copy(),
        qualified=qualified,
        result=t.result,
        opener=g.opener,
        **snapshot(t),
    )
    if not t.result:
        advance_inspection(t, goal)
        t.week += 1
        t.opener = max(priority, key=paid.__getitem__)
    return t


def audit(g: Game) -> None:
    items = g.deck + g.waste + sum(g.hands, []) + sum((r.placed for r in g.rooms), [])
    cards = g.stack + g.retired + sum(g.owns, []) + [r.card for r in g.rooms if r.card]
    check(Counter(items) == Counter(ITEMS * 6) and sorted(cards) == sorted(CARDS))
    if g.variant in UNORDERED_ACTIVITY_VARIANTS:
        for room in g.rooms:
            check(len(room.credited) == len(room.placed))
            if not room.dirty:
                check(len(remaining_items(room)) + len(room.credited) == len(SLOTS))
    if g.variant in TITLE_VARIANTS:
        check(g.ip == [sum(owner == p for owner in g.titles.values()) for p in SEATS])
    if g.variant == OPEN_DOOR_ROOM_PERKS:
        check(g.room_perks.keys() == g.titles.keys())
        check(all(g.room_perks[room] in g.owns[p] for room, p in g.titles.items()))
        check(all(len(g.owns[p]) == g.ip[p] + 1 for p in SEATS))
    if g.variant in CLAIMS and g.variant not in TITLE_VARIANTS:
        check(g.ip == [len(h) - 1 for h in g.owns])
    check(min(g.ip + g.cash) >= 0 and g.seen <= set(sum(g.owns, [])))
    if g.variant in WEEKLY_EXHAUST_VARIANTS:
        check(g.exhausted <= set(sum(g.owns, [])))
    paid = sum(sum(e["paid"]) for e in g.logs if e["event"] == "rent")
    check(sum(g.cash) == 32 + g.income - paid)
