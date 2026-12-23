"""House Rules 1. Talk freely, pay rent first, earn a wage only at the room pile."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass, field, replace
import re
from .plus import DECK, ROOMS, start


@dataclass(frozen=True)
class Rules:
    edition: str = "house-rules-1"
    wallet: int = 14
    rent: int = 32
    strikes: int = 3
    wage: int = 8
    split: int = 2
    target: int = 20
    weeks: int = 10
    party_points: int = 0
    party_cash: int = 0


RULES = Rules()
PLAYERS = (1, 2, 3, 4)


@dataclass(frozen=True)
class Terms:
    # Price always flows from buyer to seller. Slots use one-based bedroom positions.
    price: int
    give: int = 0
    take: int = 0
    guest_reward: str = ""

    def flip(self) -> Terms:
        other = {"": "", "C": "M", "M": "C"}[self.guest_reward]
        return Terms(-self.price, self.take, self.give, other)

    def format(self) -> str:
        return (
            self.guest_reward
            + str(self.price)
            + (f"x{self.give}{self.take}" if self.give else "")
        )


@dataclass(frozen=True)
class Door:
    terms: Terms
    guests: str = "1234"

    def label(self) -> str:
        suffix = "" if self.guests == "1234" else "@" + self.guests
        return self.terms.format() + suffix


@dataclass(frozen=True)
class Proposal:
    buyer: int
    seller: int
    room: str
    terms: Terms
    reply: int


@dataclass
class Table:
    seed: int
    opener: int
    beds: dict[int, list[str]]
    piles: dict[str, list[str]]
    cash: dict[int, int] = field(
        default_factory=lambda: dict.fromkeys(PLAYERS, RULES.wallet)
    )
    vp: dict[int, int] = field(default_factory=lambda: dict.fromkeys(PLAYERS, 0))
    week: int = 1
    strikes: int = 0
    phase: str = "promise"
    promises: dict[int, int] = field(default_factory=dict)
    sealed: dict[int, int] = field(default_factory=dict)
    visits: dict[str, list[int]] = field(default_factory=dict)
    doors: dict[str, Door] = field(default_factory=dict)
    offer: Proposal | None = None
    entry: Proposal | None = None
    result: int | None = None
    events: list[dict] = field(default_factory=list)
    rules: Rules = RULES

    @property
    def order(self) -> list[int]:
        return [(self.opener - 1 + i) % 4 + 1 for i in range(4)]

    @property
    def active(self) -> int:
        return (
            self.order[sum(map(len, self.visits.values()))]
            if self.phase == "visit"
            else 0
        )

    def due(self, p: int) -> str:
        if self.result is not None:
            return "end"
        if self.offer:
            return "reply" if self.offer.reply == p else "-"
        if self.phase == "promise":
            return "promise" if p not in self.promises else "-"
        if self.phase == "pay":
            return "pay" if p not in self.sealed else "-"
        if self.active == p:
            return "join" + self.entry.room if self.entry else "visit"
        return "-"


def initial(game: int, *, wage: int = 8) -> Table:
    if not 1 <= game <= 30:
        raise ValueError("Choose game 1 through 30")
    if type(wage) is not int or wage not in (5, 6, RULES.wage):
        raise ValueError("Choose a tested wage of $5, $6 or $8")
    rules = RULES
    if wage != RULES.wage:
        rules = replace(RULES, edition=f"{RULES.edition}-wage-{wage}", wage=wage)
    deal = start(255299 + game, "porch-14", (game - 1) % 4 + 1)
    return Table(deal.seed, deal.opener, deal.beds, deal.piles, rules=rules)


def log(g: Table, p: int, kind: str, chat: str = "", **details: object) -> None:
    g.events.append(dict(week=g.week, actor=p, kind=kind, chat=chat, **details))


def rent(g: Table, p: int, cmd: str, chat: str) -> None:
    if g.phase == "promise" and re.fullmatch(r"p\d{1,3}", cmd):
        g.promises[p] = int(cmd[1:])
        log(g, p, "promise", chat, amount=g.promises[p])
        if len(g.promises) == 4:
            g.phase = "pay"
        return
    if (
        g.due(p) != "pay"
        or chat
        or not re.fullmatch(r"\d{1,3}", cmd)
        or int(cmd) > g.cash[p]
    ):
        raise ValueError("Promise p8 or seal only a number from zero to current cash")
    g.sealed[p] = int(cmd)
    if len(g.sealed) < 4:
        return
    paid = {q: g.sealed[q] for q in PLAYERS}
    g.cash = {q: g.cash[q] - paid[q] for q in PLAYERS}
    g.strikes += int(sum(paid.values()) < g.rules.rent)
    g.opener = max(g.order[1:] + g.order[:1], key=paid.__getitem__)
    log(g, 0, "rent", paid=paid, pledges=g.promises.copy(), first=g.opener)
    g.sealed = {}
    g.phase = "visit"
    if g.strikes >= g.rules.strikes:
        g.result = 0
        g.phase = "end"


def finish_week(g: Table) -> None:
    if max(g.vp.values()) >= g.rules.target or g.week == g.rules.weeks:
        g.result = max(g.order[1:] + g.order[:1], key=lambda q: (g.vp[q], g.cash[q]))
        g.phase = "end"
    else:
        g.week += 1
        g.phase = "promise"
        g.visits = {}
        g.doors = {}
        g.promises = {}


def split_seats(guest: int, host: int, t: Terms) -> dict[str, int]:
    if not t.guest_reward:
        return {}
    if t.guest_reward == "C":
        return dict(credit=guest, cash_seat=host)
    return dict(credit=host, cash_seat=guest)


def parse_terms(s: str, *, choose: bool = False) -> Terms:
    reward = ""
    if choose:
        if not s or s[0] not in ("C", "M"):
            raise ValueError("Specify the guest's reward, C for credit or M for money")
        reward, s = s[0], s[1:]
    m = re.fullmatch(r"(-?\d{1,3})(?:x([1-3])([1-3]))?", s)
    if not m:
        raise ValueError("Use 2 or -1x23 for money and a swap")
    price, give, take = m.groups()
    return Terms(int(price), int(give or 0), int(take or 0), reward)


def validate(g: Table, deal: Proposal) -> None:
    a, b, t = deal.buyer, deal.seller, deal.terms
    if a == b or b not in PLAYERS:
        raise ValueError("Choose a different housemate")
    if not deal.room and t == Terms(0):
        raise ValueError("Use say for words alone")
    if not -g.cash[b] <= t.price <= g.cash[a]:
        raise ValueError("Settle from current cash before work")


def exchange(g: Table, deal: Proposal) -> None:
    validate(g, deal)
    a, b, t = deal.buyer, deal.seller, deal.terms
    g.cash[a] -= t.price
    g.cash[b] += t.price
    if t.give:
        x, y = g.beds[a], g.beds[b]
        i, j = t.give - 1, t.take - 1
        x[i], y[j] = y[j], x[i]
        # A previous standing swap referred to a physical card that has now left.
        for room, d in list(g.doors.items()):
            host = g.visits[room][0]
            affected = {a: t.give, b: t.take}
            if d.terms.take and (
                affected.get(host) == d.terms.take
                or any(
                    str(q) in d.guests and affected[q] == d.terms.give
                    for q in affected
                    if q != host
                )
            ):
                del g.doors[room]


def propose(g: Table, p: int, cmd: str, chat: str, rooms: str = ROOMS) -> None:
    target, _, terms = cmd[1:].partition("/")
    if target in rooms and len(target) == 1:
        hosts = g.visits.get(target, [])
        if p != g.active or len(hosts) != 1:
            raise ValueError("Ask to enter on your visit, with one host present")
        other, room = hosts[0], target
    elif re.fullmatch("[1234]", target):
        other, room = int(target), ""
    else:
        raise ValueError("Use ?K/1 or ?3/1x12")
    deal = Proposal(
        p,
        other,
        room,
        parse_terms(terms, choose=bool(room and g.rules.party_points)),
        other,
    )
    validate(g, deal)
    g.offer = deal
    log_offer(g, p, "ask", chat, deal)


def log_offer(g: Table, p: int, kind: str, chat: str, o: Proposal) -> None:
    log(
        g,
        p,
        kind,
        chat,
        buyer=o.buyer,
        seller=o.seller,
        room=o.room,
        price=o.terms.price,
        give=o.terms.give,
        take=o.terms.take,
        **split_seats(o.buyer, o.seller, o.terms),
    )


def answer(g: Table, p: int, cmd: str, chat: str) -> None:
    o = g.offer
    if not o or o.reply != p:
        raise ValueError("Wait for the housemate answering")
    if cmd.startswith("="):
        t = parse_terms(cmd[1:], choose=bool(o.room and g.rules.party_points))
        if t == o.terms:
            raise ValueError("Say yes to the existing terms")
        other = o.seller if p == o.buyer else o.buyer
        g.offer = replace(o, terms=t, reply=other)
        validate(g, g.offer)
        log_offer(g, p, "counter", chat, g.offer)
        return
    if cmd == "yes":
        exchange(g, o)
        if o.room:
            g.entry = o
    elif cmd != "no":
        raise ValueError("Use yes, no or =2x13 with original buyer paying")
    log_offer(g, p, cmd, chat, o)
    g.offer = None


def post(g: Table, p: int, r: str, s: str) -> None:
    if g.visits.get(r) != [p]:
        raise ValueError("You must be the host with an empty chair")
    if s == "!":
        g.doors.pop(r, None)
        return
    text, sep, guests = s.partition("@")
    t = parse_terms(text, choose=bool(g.rules.party_points))
    if sep and (
        not re.fullmatch("[1-4]+", guests)
        or str(p) in guests
        or len(set(guests)) != len(guests)
    ):
        raise ValueError("List invited seats once, excluding yourself")
    if -t.price > g.cash[p]:
        raise ValueError("Cannot afford that tip")
    g.doors[r] = Door(t, guests or "1234")


def enter(g: Table, p: int, r: str) -> Proposal | None:
    people = g.visits.get(r, [])
    if g.entry:
        if r != g.entry.room or g.entry.buyer != p:
            raise ValueError("Finish the agreed visit")
        deal, g.entry = g.entry, None
        return deal
    if not people:
        return None
    if len(people) > 1:
        raise ValueError("Both chairs taken")
    door = g.doors.get(r)
    if not door or str(p) not in door.guests:
        raise ValueError("No standing permission. Ask the host or go elsewhere")
    deal = Proposal(p, people[0], r, door.terms, 0)
    exchange(g, deal)
    return deal


def score(
    g: Table, p: int, r: str, slot: int, party: list[int], terms: Terms = Terms(0)
) -> dict:
    cards = g.beds[p]
    suns = sum(DECK[uid].day == r for uid in cards)
    g.vp[p] += suns
    moved = ""
    if slot:
        moved = cards[slot - 1]
        if DECK[moved].day != r:
            raise ValueError("Work only with a sun matching this room")
        cards[slot - 1] = g.piles[r].pop(0)
        g.piles[r].append(moved)
        g.cash[p] += g.rules.wage
    if g.rules.party_points:
        recipients = dict(credit=0, cash_seat=0)
        if len(party) == 2:
            if terms.guest_reward not in ("C", "M"):
                raise ValueError("An agreed split is required")
            recipients = split_seats(p, party[0], terms)
            g.vp[recipients["credit"]] += g.rules.party_points
            g.cash[recipients["cash_seat"]] += g.rules.party_cash
        return dict(
            suns=suns, moved=moved, taken=cards[slot - 1] if slot else "", **recipients
        )
    stars: dict[int, int] = {}
    share = 0
    if len(party) == 2:
        for q in party:
            moons = [DECK[u].reward for u in g.beds[q] if DECK[u].night == r]
            stars[q] = moons.count("*")
            g.vp[q] += stars[q]
            share += moons.count("$") * g.rules.split
        for q in party:
            g.cash[q] += share
    return dict(suns=suns, stars=stars, share=share, moved=moved)


def visit(g: Table, p: int, cmd: str, chat: str) -> None:
    m = re.fullmatch("([KLGS])([0-3])(?:/(.+))?", cmd)
    if not m or p != g.active:
        raise ValueError("On your turn use L0 or L2/1")
    r, slot, door = m[1], int(m[2]), m[3]
    deal = enter(g, p, r)
    if deal and door:
        raise ValueError("Second visitor cannot set a door")
    party = g.visits.setdefault(r, [])
    party.append(p)
    t = deal.terms if deal else Terms(0)
    totals = score(g, p, r, slot, party, t)
    if door:
        post(g, p, r, door)
    if deal:
        g.doors.pop(r, None)
    log(
        g,
        p,
        "visit",
        chat,
        room=r,
        slot=slot,
        host=deal.seller if deal else 0,
        negotiated=bool(deal and deal.reply),
        price=t.price,
        give=t.give,
        take=t.take,
        door=door or "",
        **totals,
    )
    if sum(map(len, g.visits.values())) == 4:
        finish_week(g)


def stage(table: Table, p: int, line: str) -> Table:
    if type(p) is not int or p not in PLAYERS or table.result is not None:
        raise ValueError("Invalid seat or game over")
    # The event stream is append-only. No events are shared with mutable live values.
    g = deepcopy(table, {id(table.events): table.events.copy()})
    cmd, _, chat = line.strip().partition(" ")
    if g.phase == "pay":
        rent(g, p, cmd, chat)
    elif cmd == "say" and chat:
        log(g, p, "say", chat)
    elif g.offer:
        answer(g, p, cmd, chat)
    elif g.entry:
        visit(g, p, cmd, chat)
    elif cmd.startswith("?"):
        propose(g, p, cmd, chat)
    elif g.phase == "promise":
        rent(g, p, cmd, chat)
    elif re.fullmatch("[KLGS]/.+", cmd):
        post(g, p, cmd[0], cmd[2:])
        log(g, p, "door", chat, room=cmd[0], door=cmd[2:])
    else:
        visit(g, p, cmd, chat)
    return g
