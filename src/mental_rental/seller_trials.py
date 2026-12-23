"""Offline price interventions with frozen buyers, never invoked by a bot."""

from .bargaining import observe, advance
from .learned_seller import price_limit, signals
from .market_trials import offer_at, requote, continue_offer, outcome
from .model import Data, Rules, State, setup, digest
from .simulation import play_from


def price_trial(r: Rules, before: State, pending: State) -> Data:
    buyer, seller, key, original = offer_at(r, pending)
    view = observe(r, before, seller)
    m = view.strategy
    if m is None or key not in view.hand:
        raise ValueError("Expected a strategy seller holding the proposed card")
    cap = price_limit(r, view.balances[buyer])
    if not 1 <= original <= cap:
        raise ValueError("Baseline ask outside the experiment")
    index = (
        int(digest(["seller-explore-v1", before.streams.seed, before.sequence]), 16)
        % cap
    )
    branches = []
    prices = []
    for price in range(1, cap + 1):
        trial = requote(r, before, pending, price)
        step = advance(r, trial)
        if not step or step[1] not in (
            "OFFER_ACCEPTED",
            "OFFER_REJECTED",
            "COUNTEROFFER_CREATED",
        ):
            raise ValueError("Unexpected first response")
        state, kind, _ = step
        counter = 0
        if kind == "COUNTEROFFER_CREATED":
            counter = state.talk["pending"]["terms"][1]["value"]
            if not 0 < counter < price:
                raise ValueError("Expected a lower buyer counter")
        observation = signals(r, m, buyer, key, view.months, view.balances, price)
        prices.append(dict(inputs=observation, reply=kind, counter=counter))
        branches.append(trial)
    sold = continue_offer(r, branches[index], True)
    held = continue_offer(r, branches[index], False)
    return dict(
        seller=seller,
        buyer=buyer,
        card=key,
        sequence=pending.sequence,
        month=pending.month,
        original=original,
        price=index + 1,
        prices=prices,
        sell=outcome(r, sold, seller),
        keep=outcome(r, held, seller),
    )


def collect_sales(r: Rules, seed: int, limit: int) -> list[Data]:
    cfg = r.scenario["planner"]
    if "learned_sellers" in cfg or set(cfg["learned_buyers"]["seats"]) != set(
        r.scenario["seats"]
    ):
        raise ValueError("Expected frozen learned buyers and original sellers")
    samples: list[tuple[State, State]] = []
    play_from(r, setup(r, seed), samples=samples)
    eligible = [
        (a, b)
        for a, b in samples
        if r.cards[b.talk["pending"]["terms"][0]["value"]].rooms
    ]
    chosen = sorted(
        eligible, key=lambda pair: digest(["seller-sample-v1", seed, pair[1].sequence])
    )[:limit]
    return [
        price_trial(r, a, b)
        for a, b in sorted(chosen, key=lambda pair: pair[1].sequence)
    ]
