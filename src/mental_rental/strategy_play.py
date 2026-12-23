"""Tabletop adapter. Estimate the consequences of visible plans in points."""

from .engine import eligible, owned, score
from .model import Rules, State
from .social import trust
from .strategy import utility
from .territory import Action, control, shift_bonus


def liquidity(r: Rules, cash: int, reserve: int) -> float:
    """One ordinary earning action is worth about two points. Surplus has less use."""
    wage = max(1, r.config["work_wage"])
    limit = max(wage, reserve)
    return (2.1 * min(cash, limit) + 0.45 * min(wage, max(0, cash - limit))) / wage


def holding(r: Rules, s: State, p: str) -> float:
    """Only one goal can convert at inspection. Future options are discounted."""
    me = s.players[p]
    live = [r.cards[k].vp for k in me.hand if r.cards[k].goal and eligible(r, s, p, k)]
    return max(live, default=0) * 0.80


def position(r: Rules, s: State, p: str) -> float:
    rooms = {s.installed[k][1] for k in owned(s, p)}
    shifts = r.scenario["jobs"]["shifts"]
    gains = (
        shift_bonus(r, s, t)
        for t in sorted(rooms.intersection(shifts))
        if control(r, s, t) == p
    )
    # Future control has diminishing returns as the lease runs out.
    return sum(0.4 + 0.25 * g for g in gains) * min(
        1, (r.config["lease_months"] - s.month) / 3
    )


def projected(r: Rules, s: State, p: str, w: dict[str, float]) -> float:
    me = s.players[p]
    top = max(score(r, s, q) for q in s.order if q != p)
    risk = max(0, me.rent - me.cash) / max(1, me.rent) if s.actions[p] == 1 else 0.0
    return utility(
        w,
        progress=score(r, s, p),
        competition=-0.53 * top,
        cash=liquidity(r, me.cash, me.rent),
        safety=-1.2 * risk,
        options=holding(r, s, p),
        position=position(r, s, p),
    )


def spend(r: Rules, s: State, p: str, a: Action, w: dict[str, float]) -> float:
    """Give up the option to score, weigh a rescue and the benefit to competitors."""
    card = r.cards[a.card]
    left = r.config["lease_months"] - s.month
    cost = 0.65 if eligible(r, s, p, a.card) else 0.25 * min(1, left / 2)
    transfers = [q for q in a.targets if q != p]
    helped = sum(
        min(card.effect["amount_each"], max(0, s.players[q].rent - s.players[q].cash))
        for q in transfers
    )
    if card.temporary:
        transfers = [q for q in s.order if q != p and s.actions[q]]
    rival = max((q for q in s.order if q != p), key=lambda q: score(r, s, q))
    return utility(
        w,
        options=-cost * card.vp,
        competition=-(0.35 if a.targets else 0.14) * (rival in transfers),
        safety=(0.29 + 0.22 * s.strikes) * helped,
        trust=0.14 * sum(trust(s, p, q) for q in transfers),
    )


def draw_value(
    r: Rules, s: State, p: str, a: Action, w: dict[str, float], amount: float
) -> float:
    """Adjust blind draws for likely personal use and visible demand only."""
    if not amount:
        return 0.0
    hand = s.players[p].hand
    stock = sum(r.cards[k].deck == a.mode for k in hand)
    buyers = sum(v.cash > v.rent for q, v in s.players.items() if q != p)
    market = (
        buyers / max(1, len(s.order) - 1)
        if r.scenario["negotiation"]["attempts"]
        else 0.0
    )
    tilted = utility(w, options=0.32, trade=0.30 * market)
    return amount * (0.68 + tilted) / (1 + 0.18 * stock)
