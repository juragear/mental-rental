"""Bedrooms 1.0. Fixed personal boards and five ownerless shared rooms."""

from collections import Counter
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from itertools import combinations
from random import Random
from threading import Lock

from .bedroom_cards import (
    AGENT_EDITIONS,
    CREDIT_EDITIONS,
    VISIT_EDITIONS,
    social_effect,
    FURNITURE,
    GOALS,
    get_card,
    EDITIONS,
    reward,
)
from .model import Data
from .variety_print import VARIETY_EDITIONS
from .room_rent import resolve
from .variety_cards import connections
from .variety_effects import activate

VERSION = "bedrooms-1"
SEATS = ("P1", "P2", "P3", "P4")
COMMON = ("R05", "R06", "R07", "R08", "R09")
CAPACITY = 3
TARGET = 16
WEEK_TARGETS = {"weeks": 15, "weeks20": 20, "initiative": 20}
LAST_WEEK = 10


@dataclass
class Home:
    seed: int
    hands: dict[str, list[str]]
    deck: list[str]
    reserve: list[str]
    rooms: dict[str, list[str]] = field(
        default_factory=lambda: {p: [] for p in SEATS + COMMON}
    )
    points: dict[str, int] = field(default_factory=lambda: dict.fromkeys(SEATS, 0))
    cash: dict[str, int] = field(default_factory=lambda: dict.fromkeys(SEATS, 8))
    capacity: int = 2
    doors: dict[str, list[str]] = field(default_factory=dict)
    discard: list[str] = field(default_factory=list)
    month: int = 1
    turn: int = 0
    strikes: int = 0
    status: str = "running"
    winner: str = ""
    edition: str = "base"
    starter: str = ""

    @property
    def stamp(self) -> str:
        # Preserve the saved counter for older recordings.
        unit = "W" if self.edition in WEEK_TARGETS else "M"
        return f"{unit}{self.month}.{self.turn}"

    @property
    def seats(self) -> tuple[str, ...]:
        return SEATS[: len(self.points)]

    @property
    def order(self) -> tuple[str, ...]:
        j = (self.month - 1) % len(self.seats)
        if self.edition == "initiative":
            j = self.seats.index(self.starter)
        return self.seats[j:] + self.seats[:j]

    @property
    def active(self) -> str:
        if self.status != "running" or self.turn == 2 * len(self.seats):
            return ""
        return self.order[self.turn % len(self.seats)]

    @property
    def rent(self) -> int:
        return 20 + 3 * sum(space(self.rooms[t]) == 0 for t in COMMON)


def start(
    seed: int, capacity: int = 2, *, edition: str = "base", players: int = 4
) -> Home:
    if edition not in EDITIONS:
        raise ValueError("Unknown card edition")
    if type(capacity) is not int or capacity not in (1, 2, 4):
        raise ValueError("Expected one, two or four shared seats")
    if edition in AGENT_EDITIONS and capacity != 2:
        raise ValueError("Company needs exactly two shared seats")
    if type(seed) is not int or not 0 <= seed < 2**53:
        raise ValueError("Expected a non-negative whole seed")
    if (
        type(players) is not int
        or players not in (2, 3, 4)
        or (players != 4 and edition != "icon")
    ):
        raise ValueError("Only Icon supports smaller tables of two or three players")
    seats = SEATS[:players]
    rng = Random(seed)
    items, goals = FURNITURE.copy(), GOALS.copy()
    rng.shuffle(items)
    rng.shuffle(goals)
    hands = {
        p: items[i * 3 : i * 3 + 3] + goals[i * 2 : i * 2 + 2]
        for i, p in enumerate(seats)
    }
    return Home(
        seed,
        hands,
        items[3 * players :],
        goals[2 * players :],
        capacity=capacity,
        edition=edition,
        starter=seats[0] if edition == "initiative" else "",
        rooms={k: [] for k in seats + COMMON},
        cash=dict.fromkeys(seats, 8),
        points=dict.fromkeys(seats, 0),
    )


def space(items: list[str]) -> int:
    return CAPACITY - sum(get_card(k).slots for k in items)


def replacements(stock: list[str], item: str) -> list[tuple[str, ...]]:
    """Allow swapping a single piece at will or clearing the minimum for a larger one."""
    need = get_card(item).slots - space(stock)
    ways: list[tuple[str, ...]] = [()] if need <= 0 else []
    for n in range(1, max(need, 1) + 1):
        for group in combinations(stock, n):
            sizes = [get_card(x).slots for x in group]
            if sum(sizes) >= need and (n == 1 or sum(sizes) - min(sizes) < need):
                ways.append(group)
    return ways


def _together(visit: Data, other: str, left: int, edition: str) -> None:
    """Allocate remaining cards after the normal draw, then the two rewards."""
    effect = social_effect(visit["effect"], edition)
    if effect is None:
        return
    points, dollars, cards = effect.bonus
    visit["vp"] += points
    visit["cash"] += dollars
    visit["draws"] = min(left, visit["draws"] + cards)
    vp, cash, draws = effect.partner
    visit["partner"] = dict(
        player=other, vp=vp, cash=cash, draws=min(left - visit["draws"], draws)
    )


def visits(
    s: Home, p: str, rooms: dict[str, list[str]], left: int, t: str
) -> list[Data]:
    """A facility here can power one bedroom card or a one-shot from the visitor's hand."""
    others = s.doors.get(t, []) if s.edition in AGENT_EDITIONS and t in COMMON else []
    partner = others[0] if len(others) == 1 and others[0] != p else ""
    effects = rooms[p]
    if s.edition not in AGENT_EDITIONS or partner:
        effects = effects + [k for k in s.hands[p] if not get_card(k).slots]
    if s.edition in VARIETY_EDITIONS:
        return connections(t, rooms[t], effects, partner, s.edition)
    result = []
    for k in rooms[t]:
        icon = get_card(k, s.edition).supplies
        for y in effects:
            c = get_card(y, s.edition)
            if icon and c.needs == icon and y != k:
                vp, cash, draws = reward(c, t in COMMON, s.edition)
                visit = dict(
                    item=k,
                    room=t,
                    effect=y,
                    cash=cash,
                    vp=vp,
                    draws=min(left, draws),
                )
                if partner:
                    _together(visit, partner, left, s.edition)
                result.append(visit)
    return result


def open_rooms(s: Home, p: str) -> tuple[str, ...]:
    return (p,) + tuple(t for t in COMMON if len(s.doors.get(t, [])) < s.capacity)


def moves(s: Home) -> list[Data]:
    if not (p := s.active):
        return []
    result: list[Data] = [
        dict(
            index=0,
            kind="Work",
            card="",
            room="",
            returns=[],
            cost=0,
            rent=s.rent,
            visits=[],
        )
    ]
    available = open_rooms(s, p)
    for t in available:
        options = visits(s, p, s.rooms, max(0, len(s.deck) - 1), t)
        result.append(
            dict(
                index=len(result),
                kind="Draw" if s.deck else "Home",
                card="",
                room=t,
                returns=[],
                cost=0,
                rent=s.rent,
                visits=options,
            )
        )
    _installations(s, p, available, result)
    return result


def install_price(s: Home, destination: str, key: str, removed: tuple[str, ...]) -> int:
    """Only displaced personal pieces offset the sticker price. No cash refunds."""
    price = get_card(key).price
    if s.edition in CREDIT_EDITIONS and destination == s.active:
        price -= sum(get_card(k).price for k in removed)
    return max(price, 0)


def _installations(
    s: Home, p: str, available: tuple[str, ...], result: list[Data]
) -> None:
    """Preserve existing move order, then append bedroom installs on shared visits."""
    extra: list[Data] = []
    rent = s.rent
    for k in s.hands[p]:
        c = get_card(k)
        if c.price > s.cash[p] and s.edition not in CREDIT_EDITIONS:
            continue
        for location in c.places:
            t = p if location == "home" else location
            if t not in available:
                continue
            for group in replacements(s.rooms[t], k):
                price = install_price(s, t, k, group)
                if price > s.cash[p]:
                    continue
                board = s.rooms.copy()
                board[t] = [i for i in board[t] if i not in group] + [k]
                due = rent
                if t != p:
                    due += 3 * ((space(board[t]) == 0) - (space(s.rooms[t]) == 0))
                move = dict(
                    index=len(result),
                    kind="Play",
                    card=k,
                    room=t,
                    cost=price,
                    returns=list(group),
                    rent=due,
                    visits=visits(s, p, board, len(s.deck), t),
                )
                result.append(move)
                if t == p and s.edition in VISIT_EDITIONS:
                    for room in available[1:]:
                        options = visits(s, p, board, len(s.deck), room)
                        extra.append(
                            dict(
                                move,
                                room=room,
                                install=p,
                                visits=options,
                                returns=list(group),
                            )
                        )
    for move in extra:
        move["index"] = len(result)
        result.append(move)


def pick(index: object, options: list[Data]) -> Data:
    if type(index) is not int or not 0 <= index < len(options):
        raise ValueError("Choose an available action")
    return options[index]


def _pay(s: Home, p: str, payout: Data) -> None:
    s.points[p] += payout["vp"]
    s.cash[p] += payout["cash"]
    for _ in range(payout["draws"]):
        s.hands[p].append(s.deck.pop(0))


def turn(s: Home, index: int, visit: int | None, answers: object = None) -> Data:
    """Private mutation only on an isolated, staged copy."""
    m = pick(index, moves(s))
    p, t = s.active, m["room"]
    v = {} if visit is None else pick(visit, m["visits"])
    if m["kind"] == "Work":
        s.cash[p] += 8
    drawn = s.deck.pop(0) if m["kind"] == "Draw" else ""
    if drawn:
        s.hands[p].append(drawn)
    if t:
        s.doors.setdefault(t, []).append(p)
    if m["kind"] == "Play":
        dest = m["install"] if "install" in m else t
        for item in m["returns"]:
            s.rooms[dest].remove(item)
            (s.hands[p] if p == dest else s.discard).append(item)
        s.hands[p].remove(m["card"])
        s.rooms[dest].append(m["card"])
        s.cash[p] -= m["cost"]
    if s.edition in VARIETY_EDITIONS:
        v = activate(s, p, v, answers)
    elif v:
        y = v["effect"]
        if y in s.hands[p]:
            s.hands[p].remove(y)
            s.discard.append(y)
        _pay(s, p, v)
        if partner := v.get("partner"):
            _pay(s, partner["player"], partner)
    s.turn += 1
    if s.turn % len(s.seats) == 0:
        s.doors.clear()
    return dict(
        player=p,
        action=m["kind"],
        **({"drawn": drawn} if drawn and s.edition in VARIETY_EDITIONS else {}),
        room=t,
        **({"install": p} if "install" in m else {}),
        card=m["card"],
        cost=m["cost"],
        returns=m["returns"],
        visit=v,
    )


def exchange(
    s: Home, seller: str, buyer: str, item: str, swap: str, amount: int
) -> Data:
    if seller == buyer or seller not in s.seats or buyer not in s.seats:
        raise ValueError("Two different players must agree")
    if type(amount) is not int or not -s.cash[seller] <= amount <= s.cash[buyer]:
        raise ValueError("Enter an affordable whole amount")
    if not isinstance(swap, str) or (not swap and amount <= 0):
        raise ValueError("A sale needs a positive price or an exchange")
    legs = [(seller, buyer, item)]
    if swap:
        legs.append((buyer, seller, swap))
    for p, q, k in legs:
        if k not in s.hands[p] or not get_card(k).slots or (q == seller and k == item):
            raise ValueError("Choose distinct furniture from each hand")
        s.hands[p].remove(k)
        s.hands[q].append(k)
    s.cash[seller] += amount
    s.cash[buyer] -= amount
    return dict(seller=seller, buyer=buyer, item=item, amount=amount, swap=swap)


def _award(s: Home) -> None:
    """Compare settled scores, cash, occupied bedroom slots, then seat order."""
    s.status = "survived"
    s.winner = max(
        s.seats,
        key=lambda p: (s.points[p], s.cash[p], CAPACITY - space(s.rooms[p])),
    )


def inspect(s: Home, promises: dict[str, int], bids: dict[str, int]) -> Data:
    if (
        s.turn != 2 * len(s.seats)
        or not isinstance(promises, dict)
        or not isinstance(bids, dict)
    ):
        raise ValueError("Wait for two circuits and collect four bids")
    bill = resolve(list(s.order), s.cash, s.rent, promises, bids)
    for p, n in bill.paid.items():
        s.cash[p] -= n
    s.strikes += int(bool(bill.short))
    weekly = s.edition in WEEK_TARGETS
    final = s.month == (LAST_WEEK if weekly else 12)
    if s.strikes == 3 or (bill.short and final):
        s.status = "evicted"
    elif not bill.short and (
        final or (not weekly and max(s.points.values()) >= TARGET)
    ):
        _award(s)
    else:
        if s.edition == "initiative":
            # Stable max gives the first tied payer clockwise AFTER this week's starter.
            clockwise = s.order[1:] + s.order[:1]
            s.starter = max(clockwise, key=bill.paid.__getitem__)
        s.turn = 0
        s.month += 1
    return asdict(bill)


def validate(s: Home) -> None:
    roster = set(s.seats)
    if s.edition == "initiative":
        if s.starter not in roster or (s.month == 1 and s.starter != SEATS[0]):
            raise ValueError("Invalid initiative holder")
    elif s.starter:
        raise ValueError("Only the initiative edition stores a starter")
    if (
        len(roster) not in (2, 3, 4)
        or (s.edition != "icon" and len(roster) != 4)
        or any(set(data) != roster for data in (s.cash, s.points, s.hands))
        or set(s.rooms) != roster.union(COMMON)
    ):
        raise ValueError("Invalid household roster")
    stock = s.deck + s.reserve + s.discard
    for pile in [*s.hands.values(), *s.rooms.values()]:
        stock.extend(pile)
    if Counter(stock) != Counter(FURNITURE + GOALS):
        raise ValueError("Inconsistent cards")
    players = [p for group in s.doors.values() for p in group]
    for t, group in s.doors.items():
        if (t not in COMMON and (t not in s.seats or group != [t])) or len(
            group
        ) > s.capacity:
            raise ValueError("Invalid occupancy")
    if (
        min(s.cash.values()) < 0
        or len(set(players)) != len(players)
        or set(players) - roster
    ):
        raise ValueError("Inconsistent balances or visits")
    for room, items in s.rooms.items():
        tag = "home" if room in s.seats else room
        if space(items) < 0 or any(tag not in get_card(k).places for k in items):
            raise ValueError("Invalid room contents")


def stage(s: Home, body: Data) -> tuple[Home, Data]:
    """Both parties authorise a submitted trade. Never apply a partial action."""
    kind = body.get("type")
    if kind == "reset" and set(body) == {"type", "seed"}:
        return start(
            body["seed"], s.capacity, edition=s.edition, players=len(s.seats)
        ), body.copy()
    if s.status != "running":
        raise ValueError("Game over")
    t = deepcopy(s)
    turn_keys = {"type", "index", "visit"}
    if kind == "turn" and set(body) == turn_keys:
        row = turn(t, body["index"], body["visit"])
    elif (
        kind == "turn"
        and s.edition in VARIETY_EDITIONS
        and set(body) == turn_keys | {"answers"}
    ):
        if not isinstance(body["answers"], list):
            raise ValueError("Expected a list of seat responses")
        row = turn(t, body["index"], body["visit"], body["answers"])
    elif kind == "rent" and set(body) == {"type", "promises", "bids"}:
        row = inspect(t, body["promises"], body["bids"])
    elif kind == "deal" and set(body) == {
        "type",
        "seller",
        "buyer",
        "item",
        "swap",
        "amount",
    }:
        row = exchange(
            t, body["seller"], body["buyer"], body["item"], body["swap"], body["amount"]
        )
    else:
        raise ValueError("Unsupported fields or move")
    if (
        kind == "turn"
        and t.edition in WEEK_TARGETS
        and max(t.points.values()) >= WEEK_TARGETS[t.edition]
    ):
        _award(t)
    validate(t)
    return t, dict(type=kind, **row)


def snapshot(s: Home) -> Data:
    """Detach the observer record without constructing the next legal menu."""
    return dict(
        cash=s.cash.copy(),
        points=s.points.copy(),
        doors={t: list(v) for t, v in s.doors.items()},
        active=s.active,
        **({"starter": s.starter} if s.edition == "initiative" else {}),
        rent=s.rent,
        hands={t: list(v) for t, v in s.hands.items()},
        rooms={t: list(v) for t, v in s.rooms.items()},
        strikes=s.strikes,
        winner=s.winner,
        status=s.status,
        left=len(s.deck),
        capacity=s.capacity,
        cover=[],
    )


def document(s: Home, revision: int) -> Data:
    return dict(
        version=VERSION,
        cards_version=EDITIONS[s.edition],
        seed=s.seed,
        revision=revision,
        month=s.month,
        round=min(2, 1 + s.turn // len(s.seats)),
        order=list(s.seats),
        moves=moves(s),
        state=snapshot(s),
    )


class BedroomTable:
    def __init__(self, seed: int, *, edition: str = "base") -> None:
        self.current = start(seed, edition=edition)
        self.revision = 0
        self.lock = Lock()

    def state(self) -> Data:
        with self.lock:
            return document(self.current, self.revision)

    def move(self, request: object) -> Data:
        with self.lock:
            if not isinstance(request, dict):
                raise ValueError("Expected a move")
            body = request.copy()
            n = body.pop("revision", None)
            if type(n) is not int or n != self.revision:
                raise ValueError("Refresh this table before moving")
            result, row = stage(self.current, body)
            out = document(result, n + 1)
            self.current, self.revision = result, n + 1
            return dict(**out, receipt=row)
