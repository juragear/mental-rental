"""Plus One. A self-contained four-player Mental Rental design experiment."""

from __future__ import annotations

from dataclasses import dataclass, field
from random import Random
from copy import deepcopy, copy
import re
from typing import NamedTuple
from .variety_print import PRINT

ROOMS = "KLGS"
NAMES = ("Mina", "Jules", "Frankie", "Kit")
ROOM_NAMES = ("Kitchen", "Lounge", "Garden", "Studio")
# Day, night, social point / social cash. Existing pieces keep their catalogue IDs.
PAIRS = {
    "KL": "11b 14 12b 17",
    "KG": "11 12 16 18",
    "KS": "19 13b 14b 20",
    "LK": "15 04 24 07",
    "LG": "24b 25 22 21",
    "LS": "27 23 30 28",
    "GK": "01 41 44b 01b",
    "GL": "41b 35 34 34b",
    "GS": "03b 13 32 39",
    "SK": "02 09 02b 06",
    "SL": "33b 03 23b 33",
    "SG": "45 22b 32b 36",
}


class Piece(NamedTuple):
    uid: str
    name: str
    day: str
    night: str
    reward: str

    @property
    def code(self) -> str:
        return self.day + self.night + self.reward


def catalogue() -> dict[str, Piece]:
    cards = {}
    for pair, ids in PAIRS.items():
        for pos, item in enumerate(ids.split()):
            uid = "F" + item[:2] + ("#2" if item.endswith("b") else "#1")
            cards[uid] = Piece(
                uid, PRINT[uid][0], pair[0], pair[1], "*" if pos < 2 else "$"
            )
    return cards


DECK = catalogue()


class Edition(NamedTuple):
    rent: int
    start: int
    wage: int
    social: int
    target: int = 20
    weeks: int = 10
    moving_job: bool = False
    must_pay: bool = False
    release: bool = False
    rent_first: bool = False
    final_bill: bool = False
    swap_job: bool = False
    move_scored: bool = False
    call_now: bool = False
    shared_stars: bool = False
    pitches: bool = False
    split_rewards: bool = False
    lease_value: int = 0
    standing_price: bool = False
    cash_out: bool = False
    hospitality: bool = False


EDITIONS = {
    "porch-1": Edition(24, 6, 8, 4),
    "porch-2": Edition(24, 6, 8, 4, moving_job=True, must_pay=True, release=True),
}
EDITIONS["porch-3"] = EDITIONS["porch-2"]._replace(rent_first=True)
EDITIONS["porch-4"] = EDITIONS["porch-3"]._replace(final_bill=True)
EDITIONS["porch-5"] = EDITIONS["porch-4"]._replace(swap_job=True)
EDITIONS["porch-6"] = EDITIONS["porch-5"]._replace(move_scored=True)
EDITIONS["porch-7"] = EDITIONS["porch-5"]._replace(call_now=True)
EDITIONS["porch-8"] = EDITIONS["porch-7"]._replace(move_scored=True, rent=32)
EDITIONS["porch-9"] = EDITIONS["porch-8"]._replace(shared_stars=True)
EDITIONS["porch-10"] = EDITIONS["porch-8"]._replace(pitches=True)
EDITIONS["porch-11"] = EDITIONS["porch-9"]._replace(pitches=True)
EDITIONS["porch-12"] = EDITIONS["porch-8"]._replace(split_rewards=True, social=2)
EDITIONS["porch-13"] = EDITIONS["porch-9"]._replace(lease_value=2)
EDITIONS["porch-14"] = EDITIONS["porch-9"]._replace(standing_price=True, cash_out=True)
EDITIONS["porch-15"] = EDITIONS["porch-10"]._replace(hospitality=True)


@dataclass(frozen=True)
class Invite:
    host: int
    price: int = 0
    only: int = 0
    give: int = 0
    want: int = 0


@dataclass
class House:
    seed: int
    edition: str
    opener: int
    beds: dict[int, list[str]]
    piles: dict[str, list[str]]
    cash: dict[int, int]
    vp: dict[int, int] = field(default_factory=lambda: dict.fromkeys(range(1, 5), 0))
    week: int = 1
    strikes: int = 0
    visits: dict[str, list[int]] = field(default_factory=dict)
    offers: dict[str, Invite] = field(default_factory=dict)
    promises: dict[int, int] = field(default_factory=dict)
    bids: dict[int, int] = field(default_factory=dict)
    result: int | None = None
    history: list[dict] = field(default_factory=list)
    called: str = ""
    counter: Invite | None = None
    agreed: bool = False
    talk: list[tuple[int, str, str]] = field(default_factory=list)
    pitches: dict[int, Invite | None] = field(default_factory=dict)

    @property
    def rules(self) -> Edition:
        return EDITIONS[self.edition]

    @property
    def order(self) -> list[int]:
        return [(self.opener + i - 1) % 4 + 1 for i in range(4)]

    def due(self, p: int) -> str:
        if self.result is not None:
            return "end"
        if self.counter:
            return "answer" if p == self.counter.host else "-"
        if self.called:
            if self.rules.pitches and not self.agreed:
                waiting = next(
                    (
                        q
                        for q in self.order
                        if q not in self.promises and q not in self.pitches
                    ),
                    None,
                )
                if waiting:
                    return "pitch" if p == waiting else "-"
                return "pick" if self.offers[self.called].host == p else "-"
            if p != self.offers[self.called].only:
                return "-"
            return "join" if self.agreed else "invite"
        n = len(self.promises)
        if n < 4:
            active = next(i for i in self.order if i not in self.promises)
            return "visit" if active == p else "-"
        return "bid" if p not in self.bids else "-"


def start(seed: int, edition: str, opener: int) -> House:
    if edition not in EDITIONS or opener not in range(1, 5):
        raise ValueError("Unknown printing or first player")
    stock = list(DECK)
    Random(seed).shuffle(stock)
    beds = {p: [stock.pop() for _ in range(3)] for p in range(1, 5)}
    piles = {r: stock[i::4] for i, r in enumerate(ROOMS)}
    return House(
        seed, edition, opener, beds, piles, dict.fromkeys(beds, EDITIONS[edition].start)
    )


def parse(p: int, command: str) -> tuple[str, int, Invite, int]:
    match = re.fullmatch(
        r"([KLGS])([0-3])(?:/(-?\d{1,3})(?:@([1-4]))?(?:x([1-3])([1-3]))?)?:(\d{1,3})",
        command,
    )
    if not match:
        raise ValueError("Use K0:6 or L2/-1@3x12:6")
    room, slot, price, only, give, want, pledge = match.groups()
    offer = Invite(p, int(price or 0), int(only or 0), int(give or 0), int(want or 0))
    if offer.only == p or (offer.give and not offer.only):
        raise ValueError("Reserve swaps for another named player")
    return room, int(slot), offer, int(pledge)


def deal(g: House, p: int, o: Invite) -> None:
    if o.only and o.only != p:
        raise ValueError("Seat reserved")
    if not -g.cash[o.host] <= o.price <= g.cash[p]:
        raise ValueError("Cannot settle price with current cash")
    g.cash[o.host] += o.price
    g.cash[p] -= o.price
    if o.give:
        a, b = g.beds[o.host], g.beds[p]
        i, j = o.give - 1, o.want - 1
        a[i], b[j] = b[j], a[i]


def party_rewards(
    rules: Edition, room: str, own: list[str], other: list[str]
) -> tuple[int, int]:
    source = other if rules.hospitality else own
    rewards = [DECK[c].reward for c in source if DECK[c].night == room]
    stars = rewards.count("*")
    cash = rewards.count("$")
    if rules.shared_stars:
        stars += sum(DECK[c].night == room and DECK[c].reward == "*" for c in other)
    if rules.split_rewards:
        partner = [DECK[c].reward for c in other if DECK[c].night == room]
        stars += partner.count("$")
        cash += partner.count("*")
    return stars, rules.social * cash


def night(g: House, guest: int, room: str) -> None:
    host = g.offers[room].host
    for p, other in ((guest, host), (host, guest)):
        stars, money = party_rewards(g.rules, room, g.beds[p], g.beds[other])
        g.vp[p] += stars
        g.cash[p] += money


def day_and_job(g: House, p: int, r: str, slot: int, trading: bool) -> None:
    paid_swap = g.rules.swap_job and trading
    if paid_swap and slot:
        raise ValueError("Swap is your job. Use 0 and keep the incoming piece")
    scoring = g.beds[p].copy() if g.rules.move_scored else g.beds[p]
    if slot:
        if g.rules.move_scored and DECK[scoring[slot - 1]].day != r:
            raise ValueError("Move a matching sun or keep all three")
        pile = g.piles[r]
        pile.append(g.beds[p][slot - 1])
        g.beds[p][slot - 1] = pile.pop(0)
    if bool(slot or paid_swap) == g.rules.moving_job:
        g.cash[p] += g.rules.wage
    g.vp[p] += sum(DECK[uid].day == r for uid in scoring)


def visit(g: House, p: int, command: str, chat: str) -> None:
    r, slot, offer, promise = parse(p, command)
    if g.rules.pitches and offer.only:
        raise ValueError("Call the whole table. Let the guest propose a swap")
    visitors = g.visits.setdefault(r, [])
    if len(visitors) >= 2:
        raise ValueError("Full room")
    if g.rules.release and offer.only in g.promises:
        raise ValueError("Invite only a housemate still to act")
    old = g.offers.get(r)
    if old:
        if "/" in command:
            raise ValueError("Already hosted")
        deal(g, p, old)
    day_and_job(g, p, r, slot, bool(old and old.give))
    visitors.append(p)
    if old:
        night(g, p, r)
        g.called, g.agreed = "", False
    elif offer.price < -g.cash[p]:
        raise ValueError("Cannot afford invitation")
    else:
        g.offers[r] = offer
        if g.rules.call_now and offer.only:
            g.called = r
        elif g.rules.pitches and "/" in command and len(g.promises) < 3:
            g.called = r
    if g.rules.release:
        for room, invitation in g.offers.items():
            if invitation.only == p and room != r:
                g.offers[room] = Invite(invitation.host)
    g.promises[p] = promise
    g.history.append(
        dict(
            week=g.week,
            p=p,
            cmd=command,
            chat=chat,
            room=r,
            slot=slot,
            host=old.host if old else 0,
            price=old.price if old else 0,
            trade=bool(old and old.give),
            cash=g.cash.copy(),
            vp=g.vp.copy(),
        )
    )
    if g.talk:
        g.history[-1]["talk"] = g.talk
        g.talk = []


def decline(g: House) -> None:
    original = g.offers[g.called]
    price = original.price if g.rules.standing_price else 0
    g.offers[g.called] = Invite(original.host, price)
    g.called, g.counter, g.agreed = "", None, False


def bargain(g: House, p: int, cmd: str, chat: str) -> None:
    """Only an invited guest may revise terms. A yes binds both seats."""
    offered = g.offers[g.called]
    g.talk.append((p, cmd, chat))
    if cmd == "pass":
        decline(g)
        return
    if g.counter:
        if cmd != "yes":
            raise ValueError("Respond yes or pass")
        g.offers[g.called] = g.counter
        g.counter, g.agreed = None, True
        return
    proposed = proposal(g, p, cmd)
    if proposed == offered:
        raise ValueError("Counter must change the deal")
    g.counter = proposed


def proposal(g: House, p: int, cmd: str) -> Invite:
    offered = g.offers[g.called]
    match = re.fullmatch(r"\?(-?\d{1,3})(?:x([1-3])([1-3]))?", cmd)
    if match is None:
        raise ValueError("Accept with the room move, pass, or counter with ?-2x12")
    price, give, want = match.groups()
    proposed = Invite(offered.host, int(price), p, int(give or 0), int(want or 0))
    if not -g.cash[offered.host] <= proposed.price <= g.cash[p]:
        raise ValueError("Counter must be affordable before wages")
    return proposed


def pitch(g: House, p: int, cmd: str, chat: str) -> None:
    g.pitches[p] = None if cmd == "pass" else proposal(g, p, cmd)
    g.talk.append((p, cmd, chat))
    if len(g.promises) + len(g.pitches) == 4 and not any(g.pitches.values()):
        g.pitches.clear()
        g.called = ""


def pick(g: House, p: int, cmd: str, chat: str) -> None:
    if cmd == "pass":
        g.called = ""
    else:
        match = re.fullmatch("pick([1-4])", cmd)
        offer = g.pitches.get(int(match[1])) if match else None
        if not offer:
            raise ValueError("Choose one offered seat, e.g. pick2, or pass")
        g.offers[g.called] = offer
        g.agreed = True
    g.pitches.clear()
    g.talk.append((p, cmd, chat))


def submit(g: House, p: int, mode: str, move: str) -> None:
    cmd, _, chat = move.partition(" ")
    if mode in ("pitch", "pick"):
        action = pitch if mode == "pitch" else pick
        action(g, p, cmd, chat.strip())
        return
    if mode == "answer" or (mode == "invite" and cmd[:1] not in set(ROOMS)):
        bargain(g, p, cmd, chat.strip())
        return
    if g.called and not cmd.startswith(g.called):
        raise ValueError("Join the named room or decline if terms are not agreed")
    visit(g, p, cmd, chat.strip())


def settle(g: House) -> None:
    order = g.order[1:] + [g.opener]
    paid = {p: g.bids[p] for p in g.beds}
    total = sum(paid.values())
    short = total < g.rules.rent
    g.strikes += int(short)
    for p, v in paid.items():
        g.cash[p] -= v
    first = max(order, key=paid.__getitem__)
    final = g.week == g.rules.weeks or (
        g.rules.final_bill and max(g.vp.values()) >= g.rules.target
    )
    if g.strikes >= 3 or (short and final):
        g.result = 0
    elif (not short or not g.rules.must_pay) and (
        max(g.vp.values()) >= g.rules.target or g.week == g.rules.weeks
    ):
        g.vp[first] += g.rules.lease_value
        major, minor = (paid, g.cash) if g.rules.rent_first else (g.cash, paid)
        g.result = max(order, key=lambda p: (g.vp[p], major[p], minor[p]))
    g.history.append(
        dict(
            week=g.week,
            p=0,
            open=g.opener,
            paid=paid,
            pledges=g.promises,
            strikes=g.strikes,
            next=first if g.result is None else None,
            result=g.result,
            cash=g.cash.copy(),
            vp=g.vp.copy(),
        )
    )
    if g.result and g.rules.lease_value:
        g.history[-1].update(lease_holder=first, lease_value=g.rules.lease_value)
    if final and g.rules.cash_out:
        g.history[-1]["wallet_check"] = True
    if g.result is None:
        g.week += 1
        g.opener = first
        g.offers, g.visits, g.promises, g.bids = {}, {}, {}, {}


def checkout(g: House) -> list[tuple[int, str]]:
    """The final bill in Last Call is public. Record wallets in the usual ledger."""
    if not g.rules.cash_out or len(g.promises) != 4 or g.result is not None:
        return []
    if g.week < g.rules.weeks and max(g.vp.values()) < g.rules.target:
        return []
    return [(p, str(g.cash[p])) for p in g.order if p not in g.bids]


def stage(h: House, p: int, move: str) -> House:
    if p not in h.beds:
        raise ValueError("Unknown seat")
    # Prior events are append-only. Copy the containers a move can mutate.
    g = copy(h)
    g.beds = deepcopy(h.beds)
    g.piles = deepcopy(h.piles)
    g.history = h.history.copy()
    g.talk = h.talk.copy()
    g.pitches = h.pitches.copy()
    g.cash = h.cash.copy()
    g.vp = h.vp.copy()
    g.visits = deepcopy(h.visits)
    g.offers = h.offers.copy()
    g.promises = h.promises.copy()
    g.bids = h.bids.copy()
    if g.due(p) == "bid":
        if checkout(g) and move != str(g.cash[p]):
            raise ValueError("Final bill uses every wallet in full")
        if not re.fullmatch(r"\d{1,3}", move) or int(move) > g.cash[p]:
            raise ValueError("Enter only your sealed payment, within cash")
        g.bids[p] = int(move)
        if len(g.bids) == 4:
            settle(g)
    elif g.due(p) in ("visit", "invite", "join", "answer", "pitch", "pick"):
        submit(g, p, g.due(p), move)
    else:
        raise ValueError("No decision due")
    return g
