"""One-decision replays of Company deals. No change to the playable edition."""

from .access_run import commit
from .bedroom_access import best, terms
from .bedroom_play import choices
from .bedroom_trade import market
from .bedrooms import Home, document, start
from .communal_run import inspect_month, trade
from .company_run import Table, acting, choose, policy_for
from .model import Data

VERSION = "company-money-1"


def decline(s: Home, t: Table, event: Data, prior: Data) -> Home:
    """Walk from one signed deal, retaining public information through the quote."""
    style = t.policy.style
    is_cover = event.get("kind") == "rent"
    if is_cover:
        s = trade(s, t.h, style, t.stats, None)
    elif (
        event.get("event") != "TRADE_COMMITTED" or not event.get("ask") or event["swap"]
    ):
        raise ValueError("Expected an ordinary outright purchase or a rent agreement")
    if document(s, 0)["state"] != prior:
        raise ValueError("The replay did not reach the same decision")
    if not is_cover:
        costs = {p: terms(t.h.deals, p) for p in s.cash} if t.h.deals else None
        sale = market(s, "", style.shared, t.h.distrust, costs)
        keys = ("seller", "buyer", "item", "amount", "ask", "swap")
        if not sale or not sale["accepted"] or any(sale[k] != event[k] for k in keys):
            raise ValueError("Different sale")
    # Without the purchase the rest of the turn still includes room negotiations.
    s, c, offer = choose(s, t, "")
    if is_cover:
        if not offer.get("accepted") or any(
            offer[k] != event[k] for k in ("kind", "buyer", "seller", "price", "room")
        ):
            raise ValueError("Different rent offer")
        if t.h.deals.pop() is not offer:
            raise ValueError("Expected the last cover offer")
        # Retain any exposed bluff, but keep the preferred move and drop the commitment.
        c = best(choices(s, style.shared, commitment=terms(t.h.deals, s.active)))
        offer = {}
    return commit(s, c, offer, style, t.access, t.stats, None, [])


def alternative(
    seed: int, shared: bool, month: int, turn: int, event: Data, prior: Data
) -> Home:
    s = start(seed, edition="company")
    t = Table(policy_for(shared, "full", ""), None)
    changed = False
    while s.status == "running":
        while s.active:
            if (s.month, s.turn) == (month, turn):
                s = decline(s, t, event, prior)
                changed = True
            else:
                s = acting(s, t)
        s = inspect_month(s, t.h, t.policy.style, t.stats, None)
    if not changed:
        raise ValueError("No matching decision")
    return s
