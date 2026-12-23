"""Versioned card experiments layered on the finished-room rules."""

from dataclasses import replace
from .amenity_trial import Benefit, benefit
from .decor_trial import active_decor
from .model import Rules, State, Data

# Retain the shuffle order across changes to deck composition.
PANELS = {
    "base": (False, 0),
    "thin": (False, 4),
    "theme": (True, 0),
    "rare": (True, 4),
    "luxury": (True, 5),
    "refit": (True, 5),
    "open": (True, 5),
}


def card_trial(r: Rules, variant: str) -> Rules:
    if variant not in PANELS or r.scenario.get("table", {}).get("edition") != 4:
        raise ValueError("Unknown card variant or unsupported deck")
    effects, minimum = PANELS[variant]
    version = {"refit": "furnishings-v2", "open": "furnishings-v3"}.get(
        variant, "furnishings-v1"
    )
    settings = dict(version=version, variant=variant, effects=effects, minimum=minimum)
    return replace(r, scenario=dict(r.scenario, card_trial=settings))


def thematic(r: Rules) -> bool:
    return bool(r.scenario.get("card_trial", {}).get("effects"))


def omitted(r: Rules) -> set[str]:
    limit = r.scenario.get("card_trial", {}).get("minimum", 0)
    return {
        k
        for k, c in r.cards.items()
        if limit and c.category == "Décor" and c.price >= limit and k.endswith("#2")
    }


def reduce_deck(r: Rules, s: State) -> State:
    """Filter before the first round-robin deal. Set-asides never re-enter play."""
    skip = omitted(r)
    if not skip:
        return s
    n = r.config["starting_furnishings"]
    front = [s.players[p].hand[i] for i in range(n) for p in s.order]
    deck = [k for k in front + s.decks["furnishings"] if k not in skip]
    players = {
        p: replace(s.players[p], hand=deck[j : len(front) : 4] + s.players[p].hand[n:])
        for j, p in enumerate(s.order)
    }
    return replace(
        s,
        players=players,
        decks=dict(s.decks, furnishings=deck[len(front) :]),
        discards=dict(s.discards, furnishings=sorted(skip)),
    )


def reward(r: Rules, s: State, p: str, k: str, extra: int) -> Benefit:
    """Before the fee, with deck exhaustion resolved user first."""
    b = benefit(r, s, p, k)
    left = len(s.decks["furnishings"])
    return Benefit(
        b.cash + extra,
        min(b.draws, left),
        b.host_cash,
        min(b.host_draws, max(0, left - b.draws)),
        b.refund,
    )


def utility(r: Rules, s: State, p: str, k: str, extra: int) -> int:
    b = reward(r, s, p, k, extra)
    stock = sum(bool(r.cards[i].rooms) for i in s.players[p].hand)
    draw = 0 if s.month == 12 and s.actions[p] == 0 else max(1, 4 - stock)
    return b.cash + b.draws * draw + b.refund * int(s.actions[p] > 0)


def delivery(t: State, p: str, k: str, b: Benefit, visit: Data | None) -> None:
    """Write only to a staged state. Draw piles may be shared by planner clones."""
    owner = t.installed[k][0]
    t.players[owner].cash += b.host_cash
    deck = t.decks["furnishings"]
    count = b.draws + b.host_draws
    mine, theirs = deck[: b.draws], deck[b.draws : count]
    t.players[p].hand.extend(mine)
    t.players[owner].hand.extend(theirs)
    t.decks["furnishings"] = deck[count:]
    if visit is not None:
        visit.update(
            payout=b.cash + b.host_cash,
            host_cash=b.host_cash,
            drawn=mine,
            host_drawn=theirs,
            refund=b.refund,
        )


def potential(r: Rules, s: State, p: str, k: str, t: str, free: int) -> int:
    """Estimate a card from a public placement. No rival hand or deck contents."""
    c = r.cards[k]
    if free < c.slots:
        return 1 if c.category == "Décor" else 4
    trial = replace(s, installed={**s.installed, k: (p, t)})
    if c.category == "Décor":
        return 3 if k in active_decor(r, trial) else 1
    b = benefit(r, trial, p, k)
    return b.cash + 3 * b.draws + b.refund
