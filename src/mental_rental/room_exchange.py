"""Optional negotiations over the last space. Every payment uses an existing action."""

from dataclasses import dataclass, replace

from .bedroom_access import History, Profile, best, outside, quote, terms, worth
from .bedroom_cards import get_card
from .bedroom_play import Choice, choices
from .bedroom_trade import Market, Seat
from .bedrooms import COMMON, Home
from .model import Data


@dataclass(frozen=True)
class Bid:
    player: str
    offer: int
    bluff: bool
    item: str
    ask: int
    # Research only. The other player never uses a limit to set their terms.
    limit: int


def alternative(
    s: Home, style: Profile, h: History, give: str, take: str, cash: int
) -> list[Choice]:
    """Re-plan on a private projection of the announced trade, before agreeing."""
    p = s.active
    hand = [k for k in s.hands[p] if k != give]
    if take:
        hand.append(take)
    view = replace(s, hands={p: hand}, cash={**s.cash, p: s.cash[p] + cash})
    return choices(view, style.shared, commitment=terms(h.deals, p))


def offer_item(
    s: Home, seller: str, market: Market, h: History, gain: int, using: str
) -> tuple[str, int]:
    """The visitor offers a redundant card likely to help the other bedroom."""
    q = s.active
    me = market.seat(s, q, seller, h.distrust)
    other = market.seat(s, seller, q, h.distrust)
    hand = s.hands[q]
    offers = []
    for k in sorted(hand):
        if not get_card(k).slots or k == using:
            continue
        cost = market.value(me, k, hand)
        fit = market.value(other, k, [])
        if cost <= gain and fit > cost:
            # Discount the asking price by part of the value of getting in.
            ask = max(1, (fit + cost + 1) // 2 - (gain + 1) // 2)
            offers.append((fit - cost, k, ask))
    return max(offers)[1:] if offers else ("", 0)


def interest(s: Home, room: str, seller: str, style: Profile, h: History) -> Bid | None:
    """Bid on the improvement over this visitor's best available alternative."""
    q = s.active
    committed = terms(h.deals, q)
    options = choices(s, style.shared, commitment=committed)
    c = best(options)
    if c.move["room"] != room:
        return None
    gain = worth(c, outside(options, room))
    if not gain:
        return None
    income = c.move["visits"][c.visit]["cash"] if c.visit is not None else 0
    funds = s.cash[q] - c.move["cost"] + income + 8 * int(s.turn < 4)
    spare = funds - (s.rent + 3) // 4 - committed
    relief = s.rent // 4 + min(0, terms(h.deals, seller))
    limit = max(0, min(spare, gain, relief))
    offer = (limit + 1) // 2
    bluff = (
        style.bluff
        and q != style.honest
        and offer < limit
        and q not in h.exposed
        and s.points[q] <= s.points[seller] + 1
    )
    item, ask = "", 0
    if style.market and style.skip_market not in (q, seller):
        item, ask = offer_item(
            s, seller, Market(s, style.shared), h, gain, c.move["card"]
        )
    return Bid(q, offer, bluff, item, ask, limit) if item or offer else None


def bid_list(
    s: Home, room: str, style: Profile, h: History, paid: set[str]
) -> list[Bid]:
    """Invite all remaining players, but a visitor won't buy the same opening twice."""
    if not style.access or s.active in (style.solo, style.skip_access):
        return []
    if room not in COMMON or len(s.doors.get(room, [])) != s.capacity - 1:
        return []
    bids = []
    for turn in range(s.turn + 1, (s.turn // 4 + 1) * 4):
        future = replace(s, turn=turn)
        if future.active in (style.solo, style.skip_access) or future.active in paid:
            continue
        if bid := interest(future, room, s.active, style, h):
            bids.append(bid)
    return bids


def return_item(
    s: Home, market: Market, me: Seat, them: Seat, item: str, using: str
) -> str:
    """Suggest an inexpensive swap, using public information about the visitor."""
    offers = []
    hand = s.hands[me.player]
    for k in sorted(hand):
        if not get_card(k).slots or k == using or get_card(k) == get_card(item):
            continue
        keep = market.value(me, k, hand)
        fit = market.value(them, k, [])
        if fit >= keep:
            offers.append((fit - keep, -keep, k))
    return max(offers)[2] if offers else ""


def package(
    s: Home, options: list[Choice], style: Profile, h: History, bid: Bid
) -> Data:
    """Price the changed move and the cards kept for later by the active player."""
    p, q = s.active, bid.player
    market = Market(s, style.shared)
    me = market.seat(s, p, q, h.distrust)
    them = market.seat(s, q, p, h.distrust)
    c = best(options)
    room = c.move["room"]
    fallback = outside(options, room)
    swap = return_item(s, market, me, them, bid.item, fallback.move["card"])
    hand = s.hands[p]
    best_gain = 0
    result: Data = {}
    for give in [swap, ""] if swap else [""]:
        cost = 0 if give else bid.ask
        if cost > me.cash:
            continue
        after = alternative(s, style, h, give, bid.item, -cost)
        move = outside(after, room)
        keep = market.value(me, give, hand) if give else 0
        future = (
            0
            if s.month == 12 and s.turn >= 4
            else market.value(me, bid.item, hand, give)
        )
        if move.move["card"] == bid.item:
            future = 0  # Already credited for installing it.
        gain = move.score - c.score + 12 * (future - keep) - 10 * me.caution
        if gain > best_gain:
            best_gain = gain
            result = dict(seller=q, buyer=p, item=bid.item, swap=give, amount=cost)
    return result


def agrees(s: Home, room: str, style: Profile, h: History, deal: Data) -> bool:
    """Reprice the actual counter against walking away, from the visitor's side."""
    q, p = deal["seller"], deal["buyer"]
    turn = s.turn + 1
    while turn % 4 and replace(s, turn=turn).active != q:
        turn += 1
    if not turn % 4:
        raise ValueError("Visitor must act later in this circuit")
    view = replace(s, turn=turn)
    old = choices(view, style.shared, commitment=terms(h.deals, q))
    after = alternative(view, style, h, deal["item"], deal["swap"], deal["amount"])
    c = best(after)
    if c.move["room"] != room or c.score <= outside(after, room).score:
        return False
    market = Market(view, style.shared)
    me = market.seat(view, q, p, h.distrust)
    item, swap = deal["item"], deal["swap"]
    keep = market.value(me, item, view.hands[q])
    future = 0
    if swap and c.move["card"] != swap and not market.last:
        future = market.value(me, swap, view.hands[q], item)
    gain = c.score - outside(old, room).score + 12 * (future - keep)
    return gain > 10 * me.caution


def settle(s: Home, options: list[Choice], h: History, bid: Bid) -> Data:
    """One rent counter, with the same price-bluff response as the previous policy."""
    q = bid.player
    floor, ask = quote(s, options, q, h)
    believe = bid.bluff and q not in h.bids_short and s.points[q] < 14
    accept = bid.offer >= floor and (believe or bid.offer >= ask)
    counter = 0 if accept or not bid.offer else max(bid.offer + 1, ask)
    price = (counter or bid.offer) if counter <= bid.limit else 0
    called = bid.bluff and bool(counter)
    if called and price > bid.offer:
        h.exposed.add(q)
    return dict(
        kind="rent",
        offer=bid.offer,
        floor=floor,
        limit=bid.limit,
        counter=counter,
        bluff=bid.bluff,
        called=called,
        price=price,
        accepted=bool(price),
    )


def negotiate(
    s: Home, options: list[Choice], style: Profile, h: History, paid: set[str]
) -> Data:
    """Select from public bids. Only the chosen visitor receives a counter."""
    c = best(options)
    room = c.move["room"]
    bids = bid_list(s, room, style, h, paid)
    if not bids:
        return {}

    def priority(b: Bid) -> int:
        return b.offer + int(bool(b.item)) - h.distrust.get((s.active, b.player), 0)

    bid = max(bids, key=priority)
    row = dict(
        month=s.month,
        turn=s.turn,
        room=room,
        seller=s.active,
        buyer=bid.player,
        used=False,
        attempted=False,
        original_vp=c.vp,
        outside_vp=outside(options, room).vp,
        bids=[
            dict(player=b.player, offer=b.offer, item=b.item, ask=b.ask) for b in bids
        ],
    )
    if bid.item:
        deal = package(s, options, style, h, bid)
        if deal and agrees(s, room, style, h, deal):
            return dict(row, kind="furniture", accepted=True, trade=deal)
        row["package_declined"] = True
        if not bid.offer:
            return dict(row, kind="furniture", accepted=False)
    row.update(settle(s, options, h, bid))
    if row["accepted"]:
        h.deals.append(row)
    return row
