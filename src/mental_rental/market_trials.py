"""Offline intervention on a single direct offer. Never call this from a policy."""

from .bargaining import advance, observe, record_trade, sale
from .engine import score
from .learned_market import features
from .model import Data, Rules, State, setup, digest
from .negotiation import next_party, propose, respond
from .simulation import play_from


def offer_at(r: Rules, s: State) -> tuple[str, str, str, int]:
    offer = s.talk.get("pending")
    if not offer or offer["revision"] != 1 or len(offer["terms"]) != 2:
        raise ValueError("Expected a new offer")
    item, money = offer["terms"]
    buyer, seller, k = item["target"], item["source"], item["value"]
    if (
        not r.scenario.get("open_trading")
        or item["kind"] != "hand"
        or not r.cards[k].rooms
        or money["kind"] != "cash"
        or (money["source"], money["target"]) != (buyer, seller)
        or next_party(s) != buyer
        or buyer not in r.scenario["planner"].get("profiles", {})
    ):
        raise ValueError("Expected a pending furniture purchase by a strategy seat")
    return buyer, seller, k, money["value"]


def continue_offer(r: Rules, s: State, take: bool) -> State:
    buyer, _, _, _ = offer_at(r, s)
    offer = s.talk["pending"]
    after = respond(s, buyer, offer["digest"], "accept" if take else "reject")
    record_trade(r, after, "OFFER_ACCEPTED" if take else "OFFER_REJECTED", offer)
    # A signed offer still needs the normal atomic commit before play resumes.
    return play_from(r, after).final


def outcome(r: Rules, end: State, buyer: str) -> Data:
    return dict(
        win=int(end.winner == buyer),
        winner=end.winner,
        vp=score(r, end, buyer),
        evicted=end.status == "evicted",
        final=end.hash(),
    )


def example(r: Rules, s: State, take: bool, final: State, verify: bool) -> Data:
    p, q, k, price = offer_at(r, s)
    v = observe(r, s, p)
    if not v.strategy:
        raise ValueError("Missing market observation")
    inputs = features(r, v.strategy, q, k, price, v.months, v.balances)
    other = continue_offer(r, s, not take)
    if verify and continue_offer(r, s, take) != final:
        raise ValueError("Natural response did not reproduce the reference game")
    buy, pass_ = (final, other) if take else (other, final)
    return dict(
        sequence=s.sequence,
        month=s.month,
        phase="action" if s.active else "rent",
        buyer=p,
        seller=q,
        card=k,
        price=price,
        baseline=take,
        inputs=inputs,
        buy=outcome(r, buy, p),
        decline=outcome(r, pass_, p),
    )


def collect(r: Rules, seed: int, verify: bool = False) -> list[Data]:
    """Keep straightforward buy/pass choices. Leave counteroffers to the negotiator."""
    if "learned_buyers" in r.scenario["planner"]:
        raise ValueError("Collect with baseline responses")
    pending: list[tuple[State, State]] = []
    run = play_from(r, setup(r, seed), samples=pending)
    replies = {
        e["offer"]["negotiation_id"]: e["type"]
        for e in run.negotiations
        if e["type"] in ("OFFER_ACCEPTED", "OFFER_REJECTED")
        and e["offer"]["revision"] == 1
    }
    result = []
    for _, s in pending:
        offer = s.talk["pending"]
        kind = replies.get(offer["negotiation_id"])
        if kind and r.cards[offer["terms"][0]["value"]].rooms:
            result.append(example(r, s, kind == "OFFER_ACCEPTED", run.final, verify))
    return result


def requote(r: Rules, before: State, pending: State, price: int) -> State:
    """Ask a different legal price for the same card from the original state."""
    buyer, seller, key, _ = offer_at(r, pending)
    if before.hash() != pending.talk["pending"]["state"]:
        raise ValueError("Mismatched pre-offer state")
    out = propose(r, before, seller, sale(seller, buyer, key, price))
    for field in ("attempts", "counters", "candidates"):
        out.talk[field] = pending.talk[field]
    out.talk["tried"] = list(pending.talk["tried"])
    record_trade(r, out, "OFFER_CREATED", out.talk["pending"])
    return out


def explore(r: Rules, seed: int) -> list[Data]:
    """Sample affordable seller asks. Both replies are simulated at each new price."""
    pending: list[tuple[State, State]] = []
    play_from(r, setup(r, seed), samples=pending)
    rows = []
    for before, s in pending:
        key = s.talk["pending"]["terms"][0]["value"]
        if not r.cards[key].rooms:
            continue
        buyer, _, _, original = offer_at(r, s)
        draw = int(digest(["explore-v1", seed, s.sequence]), 16)
        price = 1 + draw % s.players[buyer].cash
        revised = requote(r, before, s, price)
        step = advance(r, revised)
        if not step or step[1] not in ("OFFER_ACCEPTED", "OFFER_REJECTED"):
            continue
        take = step[1] == "OFFER_ACCEPTED"
        final = continue_offer(r, revised, take)
        row = example(r, revised, take, final, False)
        rows.append(dict(row, original_price=original))
    return rows
