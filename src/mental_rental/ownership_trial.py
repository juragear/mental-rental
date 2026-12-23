"""Separate refit v2 probes. The buyer can bid on the piece blocking a placement."""

from collections import Counter
from dataclasses import replace

from .finished_rooms import Design, Board, available, board
from .model import Rules, State
from .negotiation import Term, stage
from .territory import Action

# One new trade option, crossed with three ways of negotiating for space.
TITLE = ("title_v1", "space_title_v1", "restore_title_v1")
RESTORE = ("restore_v1", "restore_title_v1")
BIDS = ("space_bid", "space_title_v1", *RESTORE)
SPACE_PROBES = ("title_v1", *BIDS)


def title_sale(
    r: Rules,
    s: State,
    d: Design,
    spent: Counter[str],
    seller: str,
    buyer: str,
    item: str,
    amount: int,
    consent: tuple[str, ...],
) -> State:
    """Settle a signed sale in place. Keep normal secondhand transfers unchanged."""
    if (
        r.scenario.get("market_probe") not in TITLE
        or r.scenario.get("card_trial", {}).get("variant") != "refit"
        or r.scenario.get("finished_rooms") != vars(d)
        or not s.active
        or buyer == seller
        or consent != (seller, buyer)
        or buyer not in s.players
        or seller not in s.players
        or item not in s.installed
        or s.installed[item][0] != seller
        or r.rooms[s.installed[item][1]].beds
        or available(d, s, buyer, spent) < 1
        or type(amount) is not int
        or amount <= 0
    ):
        raise ValueError("Invalid in-place sale")
    table = {**r.scenario["table"], "secondhand": False}
    trial = replace(r, scenario={**r.scenario, "table": table})
    terms = Term("installed", seller, buyer, item), Term("cash", buyer, seller, amount)
    return stage(trial, s, terms)[0]


def compensation(r: Rules, s: State | None, a: Action) -> int:
    """Ask the printed reinstall cost for the owner's own pieces only."""
    if r.scenario.get("market_probe") not in RESTORE:
        return 1
    if s is None:
        raise ValueError("Need the board to price reinstalls")
    return max(
        1,
        sum(r.cards[i].price for i in a.returns if s.installed[i][0] == a.approvals[0]),
    )


def alternative(
    r: Rules, s: State, d: Design, a: Action, fee: int, replaced: Board
) -> tuple[str, str, int, Board] | None:
    """Public counterquote against one announced replacement. No hand valuations."""
    p = s.active
    if not p or len(a.returns) != 1 or r.rooms[a.room].beds:
        return None
    k = a.returns[0]
    q, room = s.installed[k]
    if q == p or room != a.room:
        return None
    view = replace(s, installed={**s.installed, k: (p, room)})
    sold = board(r, view, d)
    extra = max(0, replaced.points[q] - sold.points[q])
    return q, k, fee + max(1, r.cards[k].price) + extra, sold
