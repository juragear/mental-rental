"""Optional Bedrooms bot policy. Only an announced swap reveals a second card."""

from collections import Counter
from dataclasses import dataclass, replace

from .bedroom_cards import FURNITURE, Fixture, get_card, reward
from .bedrooms import CAPACITY, COMMON, SEATS, TARGET, Home
from .model import Data

COPIES = Counter(key.split("#")[0] for key in FURNITURE)
Distrust = dict[tuple[str, str], int]


@dataclass(frozen=True)
class Seat:
    player: str
    bed: tuple[Fixture, ...]
    free: int
    cash: int
    spare: int
    caution: int
    established: int


class Market:
    """Project only public placement options, cash, scores and room availability."""

    def __init__(self, s: Home, shared: bool) -> None:
        self.edition = s.edition
        self.shared = shared
        self.last = s.month == 12 and s.turn >= 4
        self.rent = (s.rent + 3) // 4
        self.reserve = self.rent if s.turn >= 4 or s.strikes == 2 else self.rent // 2
        self.open = {r for r in COMMON if len(s.doors.get(r, [])) < s.capacity}
        self.sources = {
            get_card(k, s.edition).supplies for r in self.open for k in s.rooms[r]
        }
        self.faced = {k.split("#")[0] for room in s.rooms.values() for k in room}

    def seat(self, s: Home, p: str, q: str, distrust: Distrust) -> Seat:
        bed = tuple(get_card(k, s.edition) for k in s.rooms[p])
        local = {c.supplies for c in bed}
        best = 0
        for c in bed:
            if c.needs in local:
                best = max(best, self.payoff(c, False))
            if c.needs in self.sources:
                best = max(best, self.payoff(c, True))
        caution = (
            int(s.points[q] > s.points[p])
            + 2 * int(s.points[q] >= TARGET - 2)
            + min(2, distrust.get((p, q), 0))
        )
        return Seat(
            p,
            bed,
            CAPACITY - sum(c.slots for c in bed),
            s.cash[p],
            max(0, s.cash[p] - self.reserve),
            caution,
            best,
        )

    def payoff(self, effect: Fixture, common: bool) -> int:
        vp, cash, draws = reward(effect, common, self.edition)
        return 5 * vp + cash + 2 * draws + int(common == self.shared)

    def link(self, a: Fixture, b: Fixture) -> int:
        """Value a source enabling a bedroom recipe or one-use goal."""
        if a.supplies != b.needs or (b.slots and "home" not in b.places):
            return 0
        home = "home" in a.places and a.slots + b.slots <= CAPACITY
        common = any(r in self.open for r in a.places)
        return max(
            self.payoff(b, False) if home else 0, self.payoff(b, True) if common else 0
        )

    def value(self, seat: Seat, key: str, hand: list[str], leaving: str = "") -> int:
        """Estimate the best additional use, with only this seat's hand if supplied."""
        c = get_card(key, self.edition)
        home = "home" in c.places
        if c in seat.bed or not (home or self.open.intersection(c.places)):
            return 0
        power = self.payoff(c, True) - 1 if home and c.needs in self.sources else 0
        for other in seat.bed:
            power = max(power, self.link(c, other))
            if home and other.supplies == c.needs and other.slots + c.slots <= CAPACITY:
                power = max(power, self.payoff(c, False))
        for k in hand:
            if k in (key, leaving):
                continue
            other = get_card(k, self.edition)
            if c == other:
                return 0
            if not other.slots:
                power = max(power, min(7, self.link(c, other)))
            elif not self.last:
                power = max(power, self.link(c, other) - 2, self.link(other, c) - 2)
        if self.last and not power:
            return 0
        code = key.split("#")[0]
        scarce = int(COPIES[code] == 1 or code in self.faced)
        fit = int(home and seat.free < c.slots)
        cost = c.price // 2 + fit
        fallback = 1 + int(c.vp > 0) + int(home and c.slots == 1)
        return max(
            0,
            max(power + 2 if power else 0, fallback) + scarce - cost - seat.established,
        )


def pitch(
    t: Market, seller: Seat, buyer: Seat, hand: list[str]
) -> tuple[str, int, int] | None:
    """Start with the seller's outside option. No access to the buyer's hand."""
    best = None
    margin = 0
    for item in sorted(hand):
        c = get_card(item)
        if not c.slots:
            continue
        expected = t.value(buyer, item, [])
        if not expected:
            continue
        keep = t.value(seller, item, hand)
        floor = max(1, keep + seller.caution - int(seller.cash < t.rent))
        gain = expected - floor
        ask = floor + (gain + 1) // 2
        if gain > margin and buyer.cash >= ask + c.price:
            best = item, ask, floor
            margin = gain
    return best


def answer(
    t: Market, seller: Seat, buyer: Seat, item: str, ask: int, hand: list[str]
) -> tuple[int, str]:
    """Counter with cash or disclose one return piece that improves the buyer's terms."""
    price = get_card(item).price
    limit = max(0, buyer.spare - price)
    cap = t.value(buyer, item, hand) - buyer.caution
    cash = max(0, min(ask, limit, cap))
    best = (cash, "")
    surplus = cap - cash if cash else -1
    for k in sorted(hand):
        if not get_card(k).slots or get_card(k) == get_card(item):
            continue
        credit = t.value(seller, k, [])
        if not credit:
            continue
        amount = max(-seller.spare, ask - credit)
        if amount > limit or amount >= cash and cash:
            continue
        value = t.value(buyer, item, hand, k)
        if not value:
            continue
        gain = value - buyer.caution - amount - t.value(buyer, k, hand)
        if gain > surplus:
            best = (amount, k)
            surplus = gain
    return best


def market(
    s: Home,
    solo: str,
    shared: bool,
    distrust: Distrust,
    commitment: dict[str, int] | None = None,
) -> Data | None:
    """One rotating seller addresses the active seat. The caller stages signed terms."""
    q = s.active
    if not q or q == solo:
        return None
    gap = 1 + ((s.month - 1) * 2 + s.turn // 4) % 3
    p = SEATS[(SEATS.index(q) + gap) % 4]
    if p == solo:
        return None
    t = Market(s, shared)
    seller, buyer = t.seat(s, p, q, distrust), t.seat(s, q, p, distrust)
    if commitment:
        seller = replace(seller, spare=max(0, seller.spare - max(0, commitment[p])))
        buyer = replace(buyer, spare=max(0, buyer.spare - max(0, commitment[q])))
    offer = pitch(t, seller, buyer, s.hands[p])
    if not offer:
        return None
    item, ask, floor = offer
    amount, swap = answer(t, seller, buyer, item, ask, s.hands[q])
    rejected = not swap and not amount
    credit = t.value(seller, swap, s.hands[p], item) if swap else 0
    accepted = not rejected and amount + credit >= floor
    changed = bool(swap) or 0 < amount < ask
    if rejected:
        reason = (
            "I need cash for rent."
            if buyer.spare <= get_card(item).price
            else "That won't improve my setup."
        )
    elif not accepted:
        reason = (
            "I'm keeping it after that broken promise."
            if distrust.get((p, q))
            else "I'd rather keep the card at that price."
        )
    elif swap:
        reason = "That swap gives us both a different play."
    elif seller.cash < t.rent:
        reason = "That helps cover my rent."
    else:
        reason = "I can afford the card and the installation."
    return dict(
        seller=p,
        buyer=q,
        item=item,
        amount=ask if rejected else amount,
        swap=swap,
        accepted=accepted,
        ask=ask,
        counter=amount if changed else None,
        reason=reason,
    )
